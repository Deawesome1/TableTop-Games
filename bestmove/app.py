"""BestMove web server. Engine answers stay private until submission."""
import json, os, random, re, time
from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
import chess
import chess.svg
from . import core
from .explain import explain
from .nlp import coach

@asynccontextmanager
async def lifespan(app):
    core.init()
    yield
app=FastAPI(title='BestMove', lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
app.mount('/static', StaticFiles(directory=core.ROOT/'static'), name='static')

@app.middleware('http')
async def security(request, call_next):
    if request.method not in ('GET','HEAD','OPTIONS'):
        origin=request.headers.get('origin')
        allowed=os.getenv('BESTMOVE_ORIGIN') or f'{request.url.scheme}://{request.headers.get("host","")}'
        if origin and origin!=allowed: return JSONResponse({'detail':'Cross-origin request rejected'},403)
        if request.headers.get('sec-fetch-site')=='cross-site': return JSONResponse({'detail':'Cross-site request rejected'},403)
        if not request.headers.get('content-type','').startswith('application/json'): return JSONResponse({'detail':'JSON required'},415)
    response=await call_next(request)
    response.headers['X-Content-Type-Options']='nosniff'
    response.headers['Referrer-Policy']='no-referrer'
    response.headers['X-Frame-Options']='DENY'
    response.headers['Content-Security-Policy']="default-src 'self'; style-src 'self'; script-src 'self' 'wasm-unsafe-eval'; worker-src 'self'; img-src 'self'; frame-ancestors 'none'; object-src 'none'; base-uri 'none'"
    if request.url.path.startswith('/api/'): response.headers['Cache-Control']='no-store'
    return response

@app.get('/')
def index(): return FileResponse(core.ROOT/'static'/'index.html')

@app.get('/pieces/{piece}.svg')
def svg(piece: str):
    if len(piece)!=1 or piece not in 'KQRBNPkqrbnp': raise HTTPException(404)
    # Remove the original SVG's generous outer whitespace without distorting artwork.
    svg=chess.svg.piece(chess.Piece.from_symbol(piece)).replace('viewBox="0 0 45 45"','viewBox="3 3 39 39"')
    return Response(svg,media_type='image/svg+xml',headers={'Cache-Control':'public, max-age=86400'})

def cookie(response,token):
    response.set_cookie('bm_session',token,max_age=core.SESSION_TTL,httponly=True,samesite='strict',secure=os.getenv('BESTMOVE_SECURE_COOKIE')=='1',path='/')

def user(db, request):
    u=core.session(db,request.cookies.get('bm_session'))
    if not u: raise HTTPException(401,'Refresh to create a session.')
    return u

def public(u): return {'username':u['username'],'guest':u['username'] is None}

@app.get('/api/me')
def me(request:Request,response:Response):
    with core.tx() as db:
        u=core.session(db,request.cookies.get('bm_session'))
        if not u:
            ident=core.uid(); db.execute('INSERT INTO users VALUES(?,?,?,?)',(ident,None,None,time.time())); cookie(response,core.new_session(db,ident)); u=db.execute('SELECT * FROM users WHERE id=?',(ident,)).fetchone()
        edition=core.today()
        daily=db.execute("SELECT * FROM runs WHERE user_id=? AND mode='daily' AND day=?",(u['id'],edition)).fetchone()
        if daily and daily['finished'] is None:
            daily,_=expire(db,daily,last_round(db,daily))
        stats=db.execute('SELECT COUNT(*) AS rounds,COALESCE(SUM(points),0) AS points,COALESCE(AVG(points),0) AS average FROM rounds JOIN runs ON runs.id=rounds.run_id WHERE runs.user_id=? AND points IS NOT NULL',(u['id'],)).fetchone()
        runs=[dict(r) for r in db.execute("SELECT id,mode,timed,day,finished FROM runs WHERE user_id=? AND finished IS NULL AND mode IN ('daily','casual','endless','refresh') AND (mode!='daily' OR day=?) AND (mode!='refresh' OR id IN (SELECT run_id FROM refresh_sets WHERE superseded=0)) ORDER BY created DESC LIMIT 10",(u['id'],edition))]
        daily_progress=None if not daily else {'finished':daily['finished'] is not None,'scores':[r[0] for r in db.execute('SELECT points FROM rounds WHERE run_id=? AND points IS NOT NULL ORDER BY n',(daily['id'],))]}
        if daily_progress is not None: daily_progress.update(grades=round_grades(db,daily['id']),id=daily['id'])
        engines=sorted({r['engine'] for r in db.execute('SELECT engine,source FROM positions') if json.loads(r['source']).get('pool')=='everyday'})
        assigned=db.execute('SELECT 1 FROM daily WHERE day=?',('everyday:'+edition,)).fetchone()
        used={p for r in db.execute('SELECT positions FROM daily') for p in json.loads(r[0])}
        available=bool(assigned) or len(set(core.pool_ids(db,True,True))-used)>=core.ROUNDS
        return {**public(u),'server_now':time.time(),'daily_reset_at':core.daily_reset_at(edition),'daily_timezone':'America/Indiana/Indianapolis','daily_available':available,'engines':engines,'daily_progress':daily_progress,'stats':dict(stats),'active':runs,'pool':len(core.pool_ids(db,True,True))+len(core.pool_ids(db,False,True)), 'streak':core.streak([r[0] for r in db.execute("SELECT day FROM runs WHERE user_id=? AND mode IN ('solo','daily') AND finished IS NOT NULL",(u['id'],))],core.today()), 'day':edition}

class Auth(BaseModel):
    username:str=Field(min_length=3,max_length=24)
    password:str=Field(min_length=10,max_length=128)

def throttle(request):
    key=request.client.host if request.client else 'unknown'; now=time.time()
    with core.tx() as db:
        row=db.execute('SELECT * FROM auth_limits WHERE key=?',(key,)).fetchone()
        if row and now-row['start']<300:
            if row['attempts']>=12: raise HTTPException(429,'Too many attempts. Try again later.')
            db.execute('UPDATE auth_limits SET attempts=attempts+1 WHERE key=?',(key,))
        else: db.execute('INSERT OR REPLACE INTO auth_limits VALUES(?,?,1)',(key,now))

def rotate(db,request,response,ident):
    old=request.cookies.get('bm_session')
    if old: db.execute('DELETE FROM sessions WHERE token=?',(core.digest(old),))
    cookie(response,core.new_session(db,ident))

@app.post('/api/register')
def register(body:Auth,request:Request,response:Response):
    throttle(request)
    name=body.username.strip()
    if not re.fullmatch(r'[A-Za-z0-9_]{3,24}',name): raise HTTPException(400,'Use 3–24 letters, numbers or underscores.')
    hashed=core.password_hash(body.password)
    with core.tx() as db:
        u=user(db,request)
        if u['username']: raise HTTPException(409,'Already signed in.')
        if db.execute('SELECT 1 FROM users WHERE username=?',(name,)).fetchone(): raise HTTPException(409,'Username unavailable.')
        db.execute('UPDATE users SET username=?,password=? WHERE id=?',(name,hashed,u['id']))
        rotate(db,request,response,u['id'])
        return {'username':name,'guest':False}

@app.post('/api/login')
def login(body:Auth,request:Request,response:Response):
    throttle(request)
    with core.tx() as db:
        u=db.execute('SELECT * FROM users WHERE username=?',(body.username.strip(),)).fetchone()
        stored=u['password'] if u else '00'*16+':'+ '00'*32
        if not core.verify_password(body.password,stored) or not u: raise HTTPException(401,'Incorrect username or password.')
        rotate(db,request,response,u['id']); return public(u)

@app.post('/api/logout')
def logout(request:Request,response:Response):
    with core.tx() as db:
        token=request.cookies.get('bm_session')
        if token: db.execute('DELETE FROM sessions WHERE token=?',(core.digest(token),))
    response.delete_cookie('bm_session',path='/'); return {'ok':True}

class Start(BaseModel):
    mode:str='daily'
    timed:bool=True

def getrun(db,ident,request):
    u=user(db,request)
    run=db.execute('SELECT * FROM runs WHERE id=? AND user_id=?',(ident,u['id'])).fetchone()
    if not run: raise HTTPException(404,'Run not found.')
    return run

def last_round(db,run): return db.execute('SELECT * FROM rounds WHERE run_id=? ORDER BY n DESC LIMIT 1',(run['id'],)).fetchone()

def round_grades(db, ident):
    rows=db.execute("""SELECT q.move,p.analysis FROM rounds q JOIN positions p ON p.id=q.position_id
        WHERE q.run_id=? AND q.points IS NOT NULL ORDER BY q.n""",(ident,))
    grades=[]
    for row in rows:
        analysis=json.loads(row['analysis'])
        candidate=next((x for x in analysis if x['uci']==row['move']),None)
        grades.append(core.move_grade(analysis[0],candidate) if analysis else 'Time expired')
    return grades

def completion_details(db,run,score):
    """Only completed, owned five-board runs receive their full recap."""
    rows=db.execute("""SELECT q.n,q.move,q.points,p.analysis FROM rounds q
        JOIN positions p ON p.id=q.position_id WHERE q.run_id=? AND q.points IS NOT NULL ORDER BY q.n""",(run['id'],))
    rounds=[]
    for row in rows:
        analysis=json.loads(row['analysis'])
        chosen=next((m for m in analysis if m['uci']==row['move']),None)
        rounds.append({'round':row['n'],'played':chosen['san'] if chosen else None,
                       'best':analysis[0]['san'],'points':row['points'],'grade':core.move_grade(analysis[0],chosen)})
    result={'rounds':rounds,'community':None,'record':None}
    if run['mode'] not in ('daily','solo'):return result
    # All completed official editions, including guests, rather than the top-100
    # named leaderboard. Exclude this player from the comparison.
    peers=db.execute("""SELECT SUM(q.points) AS score FROM runs r JOIN rounds q ON q.run_id=r.id
        WHERE r.mode=? AND r.day=? AND r.timed=? AND r.finished IS NOT NULL AND r.user_id<>?
        GROUP BY r.id HAVING COUNT(q.points)=5""",(run['mode'],run['day'],run['timed'],run['user_id'])).fetchall()
    histogram={}
    for peer in peers:
        value=peer['score'];histogram[value]=histogram.get(value,0)+1
    result['community']={'count':len(peers),'below':sum(n for value,n in histogram.items() if value<score),
                         'tied':histogram.get(score,0),'scores':histogram}
    history=db.execute("""SELECT r.day,SUM(q.points) AS score FROM runs r JOIN rounds q ON q.run_id=r.id
        WHERE r.user_id=? AND r.mode IN ('daily','solo') AND r.finished IS NOT NULL
        GROUP BY r.id HAVING COUNT(q.points)=5""",(run['user_id'],)).fetchall()
    # Preserve historical editions while treating any legacy duplicate date once.
    by_day={}
    for row in history:by_day[row['day']]=max(by_day.get(row['day'],0),row['score'])
    values=list(by_day.values())
    result['record']={'played':len(values),'average':round(sum(values)/len(values)) if values else 0,
                      'best':max(values,default=0),'streak':core.streak(by_day,core.today())}
    return result


def snapshot(db,run,row=None):
    out={'id':run['id'],'mode':run['mode'],'timed':bool(run['timed']),'total':run['total'],'day':run['day'],'finished':run['finished'] is not None,'server_now':time.time(),'daily_reset_at':core.daily_reset_at(run['day']) if run['mode'] in ('solo','daily') and run['day'] else None,'score':db.execute('SELECT COALESCE(SUM(points),0) FROM rounds WHERE run_id=?',(run['id'],)).fetchone()[0], 'scores':[r[0] for r in db.execute('SELECT points FROM rounds WHERE run_id=? AND points IS NOT NULL ORDER BY n',(run['id'],))], 'closed':(run['mode'] in ('solo','daily') and run['day']!=core.today()) or core.refresh_closed(db,run)}
    out['grades']=round_grades(db,run['id'])
    out['best_count']=out['grades'].count('Best move')
    if out['finished'] and run['mode'] in ('daily','solo','refresh'):
        out['completion']=completion_details(db,run,out['score'])
    if row is None: return out
    pos=db.execute('SELECT * FROM positions WHERE id=?',(row['position_id'],)).fetchone()
    board=chess.Board(pos['fen']); out.update({'round':row['n'],'fen':pos['fen'],'turn':'White' if board.turn else 'Black','deadline':row['deadline'],'starts_at':row['started'],'legal':[m.uci() for m in board.legal_moves] if row['points'] is None else [],'result':None})
    if row['points'] is not None:
        analysis=json.loads(pos['analysis']); chosen=next((x for x in analysis if x['uci']==row['move']),None)
        out['result']={'points':row['points'],'grade':core.move_grade(analysis[0],chosen),'expected_loss':core.expected_loss(analysis[0],chosen),'move':row['move'],'chosen':chosen,'rank':next((i+1 for i,x in enumerate(analysis) if x['uci']==row['move']),None),'moves':[{**x,'points':core.points(analysis[0],x),'grade':core.move_grade(analysis[0],x),'expected_loss':core.expected_loss(analysis[0],x)} for x in analysis],'source':json.loads(pos['source']),'engine':pos['engine'],'elapsed':row['elapsed'],'social':core.distribution(db,run,row)}
    return out

def expire(db,run,row):
    if core.refresh_closed(db,run): return run,row
    if row and row['points'] is None and row['deadline'] is not None and time.time()>=row['deadline']:
        core.finish_round(db,run,row,None,time.time()); row=last_round(db,run); run=db.execute('SELECT * FROM runs WHERE id=?',(run['id'],)).fetchone()
    return run,row

@app.post('/api/runs')
def start(body:Start,request:Request):
    modes={'solo':'daily','daily':'daily','practice':'casual','casual':'casual','unlimited':'endless','endless':'endless','refresh':'refresh'}
    if body.mode not in modes: raise HTTPException(400,'Invalid mode.')
    mode=modes[body.mode]
    timed=True if mode=='daily' else body.timed
    day=core.today() if mode=='daily' else None
    with core.tx() as db:
        u=user(db,request)
        if mode=='refresh':
            try: ident=core.new_refresh_run(db,u['id'],timed)
            except ValueError as e: raise HTTPException(503,str(e))
            return snapshot(db,getrun(db,ident,request))
        if day:
            existing=db.execute("SELECT * FROM runs WHERE user_id=? AND day=? AND mode='daily'",(u['id'],day)).fetchone()
        else:
            existing=db.execute("SELECT * FROM runs WHERE user_id=? AND mode=? AND timed=? AND finished IS NULL ORDER BY created DESC LIMIT 1",(u['id'],mode,int(timed))).fetchone()
        if existing:
            existing,row=expire(db,existing,last_round(db,existing)); return snapshot(db,existing,row)
        count=len(core.pool_ids(db,bool(day),True))
        if count<(1 if mode=='endless' else core.ROUNDS): raise HTTPException(503,'Everyday position bank not ready. Run the everyday preparation command in README.')
        if day:
            try: core.daily_ids(db,day,True)
            except ValueError as e: raise HTTPException(503,str(e))
        ident=core.uid(); db.execute('INSERT INTO runs VALUES(?,?,?,?,?,?,?,NULL)',(ident,u['id'],mode,int(timed),day,None if mode=='endless' else core.ROUNDS,time.time()))
        return snapshot(db,getrun(db,ident,request))

@app.get('/api/runs/{ident}')
def state(ident:str,request:Request):
    with core.tx() as db:
        run=getrun(db,ident,request); run,row=expire(db,run,last_round(db,run)); return snapshot(db,run,row)

class NextRound(BaseModel):
    intro:bool=False

@app.post('/api/runs/{ident}/next')
def next_round(ident:str,request:Request,body:NextRound=NextRound()):
    with core.tx() as db:
        run=getrun(db,ident,request); previous=last_round(db,run); run,row=expire(db,run,previous)
        if core.refresh_closed(db,run): raise HTTPException(409,'This practice set has been replaced.')
        if run['mode'] in ('solo','daily') and run['day']!=core.today(): raise HTTPException(409,'This daily edition is closed.')
        if run['finished'] or (row and (row['points'] is None or (previous and previous['points'] is None))): return snapshot(db,run,row)
        n=1 if row is None else row['n']+1
        if run['mode'] in ('solo','daily'): pos=core.daily_ids(db,run['day'],run['mode']=='daily')[n-1]
        elif run['mode']=='refresh':
            pos=json.loads(db.execute('SELECT positions FROM refresh_sets WHERE run_id=?',(ident,)).fetchone()[0])[n-1]
        else:
            ids=core.pool_ids(db,False,run['mode'] in ('casual','endless')); recent=[r[0] for r in db.execute('SELECT position_id FROM rounds WHERE run_id=? ORDER BY n DESC LIMIT ?',(ident,max(0,len(ids)-1)))]
            pos=random.SystemRandom().choice([x for x in ids if x not in recent] or ids)
        now=time.time()
        # A bounded, server-owned setup interval for every new position.
        # Reopening or replaying the request never extends the existing deadline.
        started=now+core.INTRO_SECONDS if body.intro else now
        db.execute('INSERT INTO rounds(run_id,n,position_id,started,deadline) VALUES(?,?,?,?,?)',(ident,n,pos,started,started+core.SECONDS if run['timed'] else None))
        return snapshot(db,run,last_round(db,run))

class Submit(BaseModel):
    round:int=Field(ge=1)
    move:str|None=Field(default=None,max_length=5)

@app.post('/api/runs/{ident}/submit')
def submit(ident:str,body:Submit,request:Request):
    with core.tx() as db:
        run=getrun(db,ident,request); row=last_round(db,run)
        if not row or row['n']!=body.round: raise HTTPException(409,'Round changed. Refresh your run.')
        if row['points'] is None:
            if core.refresh_closed(db,run): raise HTTPException(409,'This practice set has been replaced.')
            if time.time()<row['started']: raise HTTPException(409,'The position is still loading.')
            if run['mode'] in ('solo','daily') and run['day']!=core.today(): raise HTTPException(409,'This daily edition is closed.')
            if body.move is not None and (row['deadline'] is None or time.time()<row['deadline']):
                fen=db.execute('SELECT fen FROM positions WHERE id=?',(row['position_id'],)).fetchone()[0]
                try: chess.Board(fen).parse_uci(body.move)
                except ValueError: raise HTTPException(400,'Illegal move.')
            try: core.finish_round(db,run,row,body.move,time.time())
            except ValueError as e: raise HTTPException(400,str(e))
        return snapshot(db,getrun(db,ident,request),last_round(db,run))

@app.get('/api/leaderboard')
def leaderboard(timed:bool=True):
    with core.tx() as db:
        rows=db.execute('''SELECT u.username,SUM(q.points) AS score, SUM(CASE WHEN q.move=json_extract(p.analysis,'$[0].uci') THEN 1 ELSE 0 END) AS best, ROUND(SUM(q.elapsed),2) AS seconds FROM runs r JOIN users u ON u.id=r.user_id JOIN rounds q ON q.run_id=r.id JOIN positions p ON p.id=q.position_id WHERE r.mode='daily' AND r.day=? AND r.timed=? AND r.finished IS NOT NULL AND u.username IS NOT NULL GROUP BY r.id ORDER BY score DESC,best DESC,u.username ASC LIMIT 100''',(core.today(),int(timed))).fetchall()
        entries=[]
        for i,r in enumerate(rows):
            rank=entries[-1]['rank'] if entries and (r['score'],r['best'])==(entries[-1]['score'],entries[-1]['best']) else i+1
            entries.append({'rank':rank,**dict(r)})
        return {'day':core.today(),'timed':timed,'entries':entries}


@app.get('/healthz')
def health():
    db=core.connect()
    try:
        db.execute('SELECT 1 FROM positions LIMIT 1').fetchone()
        return {'status':'ok'}
    finally: db.close()

def reviewed_round(ident,n,request):
    with core.tx() as db:
        run=getrun(db,ident,request)
        row=db.execute('SELECT * FROM rounds WHERE run_id=? AND n=?',(run['id'],n)).fetchone()
        if not row or row['points'] is None: raise HTTPException(409,'Submit your move before requesting an explanation.')
        pos=db.execute('SELECT fen,analysis FROM positions WHERE id=?',(row['position_id'],)).fetchone()
        return explain(pos['fen'],json.loads(pos['analysis']),row['move'])

@app.get('/api/runs/{ident}/rounds/{n}/explanation')
def explanation(ident:str,n:int,request:Request):
    return reviewed_round(ident,n,request)

class CoachQuestion(BaseModel):
    question:str=Field(default='Why was the engine move better?',max_length=160)

@app.post('/api/runs/{ident}/rounds/{n}/coach')
def coaching(ident:str,n:int,body:CoachQuestion,request:Request):
    report=reviewed_round(ident,n,request)
    return coach(report,body.question)


@app.get('/api/exhibition')
def exhibition():
    # Only practice positions; never expose a daily answer or upcoming daily FEN.
    with core.tx() as db:
        ids=core.pool_ids(db,False,True)
        if not ids: return {'positions':[]}
        ids=random.SystemRandom().sample(ids,min(12,len(ids)))
        return {'positions':[db.execute('SELECT fen FROM positions WHERE id=?',(p,)).fetchone()[0] for p in ids]}

from .rooms import router as rooms_router
app.include_router(rooms_router)
