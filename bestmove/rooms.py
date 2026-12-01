"""Invite-only standard chess rooms. All moves are validated server-side."""
import json, time, secrets, re
import chess
from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field
from . import core

router=APIRouter(prefix='/api/rooms')

def actor(db,request):
    u=core.session(db,request.cookies.get('bm_session'))
    if not u: raise HTTPException(401,'Open BestMove first to establish a session.')
    return u

def room(db,code):
    if not re.fullmatch(r'[A-Za-z0-9_-]{16,40}',code): raise HTTPException(404,'Room not found.')
    r=db.execute('SELECT * FROM chess_rooms WHERE id=?',(code,)).fetchone()
    if not r: raise HTTPException(404,'Room not found.')
    return r

def board_for(r):
    b=chess.Board()
    for uci in json.loads(r['moves']): b.push_uci(uci)
    return b

def role(r,u):
    return 'white' if r['white_id']==u['id'] else 'black' if r['black_id']==u['id'] else 'spectator'

def snapshot(r,u):
    b=chess.Board(); sans=[]
    for uci in json.loads(r['moves']):
        m=b.parse_uci(uci); sans.append(b.san(m)); b.push(m)
    side=role(r,u); status=r['status']
    can_move=status=='playing' and side==('white' if b.turn else 'black')
    return {'id':r['id'],'role':side,'status':status,'fen':b.fen(),'turn':'White' if b.turn else 'Black',
            'moves':sans,'version':len(sans),'legal':[m.uci() for m in b.legal_moves] if can_move else [],
            'check':b.is_check(),'outcome':b.result() if b.is_game_over() else ('0-1' if status=='white_resigned' else '1-0' if status=='black_resigned' else None)}

@router.post('')
def create(request:Request):
    with core.tx() as db:
        u=actor(db,request); now=time.time()
        count=db.execute('SELECT COUNT(*) FROM chess_rooms WHERE white_id=? AND created>?',(u['id'],now-3600)).fetchone()[0]
        if count>=20: raise HTTPException(429,'Too many rooms created. Reuse an existing invite.')
        code=secrets.token_urlsafe(18)
        db.execute('INSERT INTO chess_rooms(id,white_id,created,updated) VALUES(?,?,?,?)',(code,u['id'],now,now))
        return snapshot(room(db,code),u)

@router.get('/{code}')
def view(code:str,request:Request):
    with core.tx() as db:
        u=actor(db,request)
        return snapshot(room(db,code),u)

@router.post('/{code}/join')
def join(code:str,request:Request):
    with core.tx() as db:
        u=actor(db,request); r=room(db,code)
        if role(r,u)=='spectator':
            if r['status']!='waiting' or r['black_id'] is not None: raise HTTPException(409,'Both seats are occupied. You can still spectate.')
            db.execute("UPDATE chess_rooms SET black_id=?,status='playing',updated=? WHERE id=?",(u['id'],time.time(),code))
        return snapshot(room(db,code),u)

class Move(BaseModel):
    move:str=Field(min_length=4,max_length=5)
    version:int=Field(ge=0)

@router.post('/{code}/move')
def move(code:str,body:Move,request:Request):
    with core.tx() as db:
        u=actor(db,request); r=room(db,code); b=board_for(r)
        if r['status']!='playing': raise HTTPException(409,'Game is not active.')
        if role(r,u)!=('white' if b.turn else 'black'): raise HTTPException(403,'It is not your turn.')
        moves=json.loads(r['moves'])
        if body.version!=len(moves): raise HTTPException(409,'Position changed. Try again.')
        try: m=b.parse_uci(body.move)
        except ValueError: raise HTTPException(400,'Illegal move.')
        if not m or m not in b.legal_moves: raise HTTPException(400,'Illegal move.')
        b.push(m);moves.append(m.uci())
        status='finished' if b.is_game_over() else 'playing'
        db.execute('UPDATE chess_rooms SET moves=?,status=?,updated=? WHERE id=?',(json.dumps(moves),status,time.time(),code))
        return snapshot(room(db,code),u)

@router.post('/{code}/resign')
def resign(code:str,request:Request):
    with core.tx() as db:
        u=actor(db,request); r=room(db,code); side=role(r,u)
        if side=='spectator': raise HTTPException(403,'Spectators cannot resign.')
        if r['status']!='playing': raise HTTPException(409,'Game is not active.')
        db.execute('UPDATE chess_rooms SET status=?,updated=? WHERE id=?',(side+'_resigned',time.time(),code))
        return snapshot(room(db,code),u)
