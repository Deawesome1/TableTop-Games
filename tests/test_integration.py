import json, shutil
import pytest
chess=pytest.importorskip('chess')
from fastapi.testclient import TestClient
from bestmove import core
from bestmove.app import app
from bestmove.prepare import candidates,analyse
import chess.engine

@pytest.fixture
def client(tmp_path,monkeypatch):
    monkeypatch.setattr(core,'DB',tmp_path/'test.db'); core.init()
    board=chess.Board(); moves=[]
    for m in board.legal_moves:
        next_board=board.copy(); next_board.push(m)
        moves.append({'uci':m.uci(),'san':board.san(m),'cp':0,'mate':None,'expectation':.5,'pv':[{'uci':m.uci(),'san':board.san(m),'fen':next_board.fen()}]})
    moves.sort(key=lambda m:m['uci']!='e2e4')
    with core.tx() as db:
        for i in range(40): db.execute('INSERT INTO positions VALUES(?,?,?,?,?)',(str(i),board.fen(),json.dumps({'white':'Test','black':'Test','date':'?','played':'e4','pool':'everyday'}),json.dumps(moves),'fixture'))
    with TestClient(app) as c: yield c

def test_flow(client):
    assert client.get('/api/me').json()['guest']
    assert client.post('/api/register',json={'username':'tester','password':'strong password 123'}).status_code==200
    r=client.post('/api/runs',json={}).json(); ident=r['id']; assert r['timed'] and r['total']==5
    for n in range(1,6):
        r=client.post(f'/api/runs/{ident}/next',json={}).json(); assert r['round']==n and r['result'] is None and 'source' not in r
        assert client.post(f'/api/runs/{ident}/submit',json={'round':n,'move':'e2e5'}).status_code==400
        r=client.post(f'/api/runs/{ident}/submit',json={'round':n,'move':'e2e4'}).json(); assert r['result']['points']==100; assert r['result']['social']['total']==1
    assert r['finished'] and r['score']==500
    assert client.get('/api/leaderboard').json()['entries'][0]['score']==500
    assert client.post('/api/runs',json={}).json()['id']==ident
    client.post('/api/logout',json={}); client.get('/api/me'); assert client.get(f'/api/runs/{ident}').status_code==404
    assert client.post('/api/login',json={'username':'tester','password':'strong password 123'}).status_code==200
    assert client.get(f'/api/runs/{ident}').json()['score']==500
    assert client.get('/pieces/K.svg').headers['content-type'].startswith('image/svg+xml')

def test_starter():
    pool=list(candidates([core.ROOT/'data'/'starter.pgn'],100)); assert len(pool)>=32 and len({s['white'] for _,s in pool})==4
    assert all(b.is_valid() and b.legal_moves.count()>=3 for b,_ in pool)

def test_real_engine():
    import os
    path=shutil.which('stockfish') or '/usr/games/stockfish'
    if not os.path.exists(path): pytest.skip('Stockfish not installed')
    b=chess.Board()
    with chess.engine.SimpleEngine.popen_uci(path) as engine:
        result=analyse(engine,b,8)
    assert len(result)==20 and all(x['pv'] for x in result)

def test_one_daily_even_with_timer(client):
    client.get('/api/me')
    a=client.post('/api/runs',json={'mode':'solo','timed':True}).json()
    b=client.post('/api/runs',json={'mode':'solo','timed':False}).json()
    assert a['id']==b['id'] and a['timed']
    r=client.post(f"/api/runs/{a['id']}/next",json={}).json()
    assert r['deadline'] is not None and r['result'] is None
    first=client.post(f"/api/runs/{a['id']}/submit",json={'round':1,'move':'e2e4'}).json()
    second=client.post(f"/api/runs/{a['id']}/submit",json={'round':1,'move':'d2d4'}).json()
    assert first['result']['move']==second['result']['move']=='e2e4'
    assert second['result']['social']['total']==1


def test_explanation_locked_until_submission(client):
    client.get('/api/me')
    run=client.post('/api/runs',json={}).json()
    ident=run['id']
    client.post(f'/api/runs/{ident}/next',json={})
    path=f'/api/runs/{ident}/rounds/1'
    assert client.get(path+'/explanation').status_code==409
    assert client.post(path+'/coach',json={'question':'Why?'}).status_code==409
    client.post(f'/api/runs/{ident}/submit',json={'round':1,'move':'e2e4'})
    r=client.get(path+'/explanation')
    assert r.status_code==200 and r.json()['score']==100
    assert client.post(path+'/coach',json={'question':'What was the reply?'}).status_code==200
    client.post('/api/logout',json={})
    client.get('/api/me')
    assert client.get(path+'/explanation').status_code==404

def test_health(client):
    assert client.get('/healthz').json()=={'status':'ok'}


def test_everyday_and_untimed_are_separate(client):
    client.get('/api/me')
    a=client.post('/api/runs',json={'mode':'daily'}).json()
    b=client.post('/api/runs',json={'mode':'practice','timed':False}).json()
    assert a['mode']=='daily' and a['timed']
    assert b['mode']=='casual' and not b['timed'] and a['id']!=b['id']
    r=client.post(f"/api/runs/{b['id']}/next",json={}).json()
    assert r['deadline'] is None
    r=client.post(f"/api/runs/{b['id']}/submit",json={'round':1,'move':'e2e4'}).json()
    assert r['result']['grade']=='Best move' and r['result']['social'] is None
    with core.tx() as db:
        assert set(core.pool_ids(db,True,True)).isdisjoint(core.pool_ids(db,False,True))
        assert db.execute("SELECT COUNT(*) FROM daily WHERE day LIKE 'everyday:%'").fetchone()[0]==1


def test_daily_progress(client):
    client.get('/api/me')
    assert client.get('/api/me').json()['daily_progress'] is None
    r=client.post('/api/runs',json={}).json()
    assert client.get('/api/me').json()['daily_progress']=={'finished':False,'scores':[],'grades':[]}
    client.post(f"/api/runs/{r['id']}/next",json={})
    client.post(f"/api/runs/{r['id']}/submit",json={'round':1,'move':'e2e4'})
    assert client.get('/api/me').json()['daily_progress']=={'finished':False,'scores':[100],'grades':['Best move']}


def test_intro_is_bounded_and_cannot_restart(client,monkeypatch):
    import time
    now=[time.time()]
    monkeypatch.setattr(time,'time',lambda:now[0])
    client.get('/api/me')
    r=client.post('/api/runs',json={}).json()
    ident=r['id']
    r=client.post(f'/api/runs/{ident}/next',json={'intro':True}).json()
    start=r['starts_at']; deadline=r['deadline']
    assert start==pytest.approx(now[0]+core.INTRO_SECONDS)
    assert deadline==pytest.approx(start+core.SECONDS)
    assert client.post(f'/api/runs/{ident}/submit',json={'round':1,'move':'e2e4'}).status_code==409
    now[0]+=.8
    again=client.post(f'/api/runs/{ident}/next',json={'intro':True}).json()
    assert again['starts_at']==start and again['deadline']==deadline
    now[0]=start+.1
    reviewed=client.post(f'/api/runs/{ident}/submit',json={'round':1,'move':'e2e4'}).json()
    assert reviewed['result']['points']==100
    assert reviewed['result']['elapsed']==pytest.approx(.1)
    next_round=client.post(f'/api/runs/{ident}/next',json={'intro':True}).json()
    assert next_round['starts_at']==pytest.approx(now[0]+core.INTRO_SECONDS)
    assert next_round['deadline']==pytest.approx(now[0]+core.INTRO_SECONDS+core.SECONDS)


def test_friend_room(client):
    client.get('/api/me')
    white_cookie=client.cookies.get('bm_session')
    r=client.post('/api/rooms',json={}).json()
    code=r['id']
    assert r['role']=='white' and r['status']=='waiting'
    client.cookies.clear()
    client.get('/api/me')
    black_cookie=client.cookies.get('bm_session')
    assert client.get('/api/rooms/'+code).json()['role']=='spectator'
    assert client.post('/api/rooms/'+code+'/join',json={}).json()['role']=='black'
    client.cookies.clear()
    client.get('/api/me')
    spectator_cookie=client.cookies.get('bm_session')
    assert client.post('/api/rooms/'+code+'/move',json={'move':'e2e4','version':0}).status_code==403
    assert client.post('/api/rooms/'+code+'/join',json={}).status_code==409
    client.cookies.clear()
    client.cookies.set('bm_session',white_cookie)
    assert client.post('/api/rooms/'+code+'/move',json={'move':'e2e5','version':0}).status_code==400
    assert client.post('/api/rooms/'+code+'/move',json={'move':'e2e4','version':0}).json()['moves']==['e4']
    client.cookies.clear()
    client.cookies.set('bm_session',black_cookie)
    assert client.post('/api/rooms/'+code+'/move',json={'move':'e7e5','version':0}).status_code==409
    assert client.post('/api/rooms/'+code+'/move',json={'move':'e7e5','version':1}).json()['moves']==['e4','e5']
    client.cookies.clear()
    client.cookies.set('bm_session',spectator_cookie)
    view=client.get('/api/rooms/'+code).json()
    assert view['moves']==['e4','e5'] and view['legal']==[]
    assert client.post('/api/rooms/'+code+'/resign',json={}).status_code==403


def test_exhibition_uses_practice_pool(client):
    data=client.get('/api/exhibition').json()
    assert 0<len(data['positions'])<=12
    with core.tx() as db:
        practice=set(core.pool_ids(db,False,True))
        assert practice.isdisjoint(core.pool_ids(db,True,True))
        allowed={db.execute('SELECT fen FROM positions WHERE id=?',(p,)).fetchone()[0] for p in practice}
        assert set(data['positions'])<=allowed


def test_unique_top_move_and_counts(client):
    client.get('/api/me')
    client.post('/api/register',json={'username':'excellent','password':'strong password 123'})
    ident=client.post('/api/runs',json={}).json()['id']
    for n in range(1,6):
        client.post(f'/api/runs/{ident}/next',json={})
        r=client.post(f'/api/runs/{ident}/submit',json={'round':n,'move':'e2e4' if n==1 else 'd2d4'}).json()
        grades=[m['grade'] for m in r['result']['moves']]
        assert grades.count('Best move')==1
        assert r['result']['grade']==('Best move' if n==1 else 'Excellent')
    assert r['best_count']==1 and r['score']==496
    assert r['grades']==['Best move']+['Excellent']*4
    assert client.get('/api/leaderboard').json()['entries'][0]['best']==1
    assert client.get('/api/leaderboard').json()['entries'][0]['score']==496
    report=client.get(f'/api/runs/{ident}/rounds/5/explanation').json()
    assert report['grade']=='Excellent' and 'strong alternative' in report['humanized']


def test_completed_daily_remains_closed_until_next_edition(client,monkeypatch):
    from datetime import date,timedelta
    today=core.today()
    client.get('/api/me')
    ident=client.post('/api/runs',json={'mode':'daily'}).json()['id']
    for n in range(1,6):
        client.post(f'/api/runs/{ident}/next',json={})
        result=client.post(f'/api/runs/{ident}/submit',json={'round':n,'move':'e2e4'}).json()
    assert result['finished'] and result['score']==500 and result['best_count']==5
    profile=client.get('/api/me').json()
    assert profile['daily_progress']['finished'] and len(profile['daily_progress']['grades'])==5
    assert ident not in [r['id'] for r in profile['active']]
    assert profile['server_now']>0
    assert client.post('/api/runs',json={'mode':'daily'}).json()['id']==ident
    assert client.post(f'/api/runs/{ident}/next',json={}).json()['round']==5
    monkeypatch.setattr(core,'today',lambda:(date.fromisoformat(today)+timedelta(days=1)).isoformat())
    profile=client.get('/api/me').json()
    assert profile['daily_progress'] is None and profile['day']!=today and profile['daily_available']
    assert client.post('/api/runs',json={'mode':'daily'}).json()['id']!=ident
    assert client.post(f'/api/runs/{ident}/next',json={}).status_code==409

def test_daily_unavailable_when_no_unused_positions(client):
    client.get('/api/me')
    with core.tx() as db:
        ids=core.pool_ids(db,True,True)
        db.execute('INSERT INTO daily VALUES(?,?)',('everyday:2000-01-01',json.dumps(ids)))
    assert client.get('/api/me').json()['daily_available'] is False

def test_refresh_profile_keeps_edition_reset_and_daily_identity(client):
    p=client.get('/api/me').json()
    assert p['daily_timezone']=='America/Indiana/Indianapolis'
    assert p['daily_reset_at']==core.daily_reset_at(p['day'])
    run=client.post('/api/runs',json={'mode':'daily'}).json()
    assert run['daily_reset_at']==p['daily_reset_at']
    for _ in range(3):
        new=client.get('/api/me').json()
        assert new['daily_reset_at']==p['daily_reset_at']
        assert client.post('/api/runs',json={'mode':'daily'}).json()['id']==run['id']

def test_fresh_five_is_random_persistent_and_unranked(client):
    client.get('/api/me')
    client.post('/api/register',json={'username':'freshplayer','password':'strong password 123'})
    daily=client.post('/api/runs',json={'mode':'daily'}).json()
    for n in range(1,6):
        client.post(f"/api/runs/{daily['id']}/next",json={})
        client.post(f"/api/runs/{daily['id']}/submit",json={'round':n,'move':'e2e4'})
    before=client.get('/api/me').json()
    first=client.post('/api/runs',json={'mode':'refresh','timed':False}).json()
    assert first['mode']=='refresh' and first['total']==5 and first['day'] is None
    with core.tx() as db:
        a=json.loads(db.execute('SELECT positions FROM refresh_sets WHERE run_id=?',(first['id'],)).fetchone()[0])
        official=core.daily_ids(db,daily['day'],True)
        assert len(set(a))==5 and set(a).isdisjoint(official)
    for n in range(1,6):
        pos=client.post(f"/api/runs/{first['id']}/next",json={}).json()
        assert pos['round']==n and pos['result'] is None
        result=client.post(f"/api/runs/{first['id']}/submit",json={'round':n,'move':'d2d4'}).json()
        assert result['result']['points']==99 and result['result']['social'] is None
    assert result['finished'] and result['score']==495
    second=client.post('/api/runs',json={'mode':'refresh','timed':False}).json()
    assert second['id']!=first['id']
    with core.tx() as db:
        b=json.loads(db.execute('SELECT positions FROM refresh_sets WHERE run_id=?',(second['id'],)).fetchone()[0])
        assert len(set(b))==5 and set(a).isdisjoint(b)
        assert official==core.daily_ids(db,daily['day'],True)
    client.post(f"/api/runs/{second['id']}/next",json={})
    third=client.post('/api/runs',json={'mode':'refresh','timed':False}).json()
    assert third['id']!=second['id']
    assert client.post(f"/api/runs/{second['id']}/next",json={}).status_code==409
    assert client.post(f"/api/runs/{second['id']}/submit",json={'round':1,'move':'e2e4'}).status_code==409
    after=client.get('/api/me').json()
    assert before['daily_progress']==after['daily_progress']
    assert before['daily_reset_at']==after['daily_reset_at']
    assert client.get('/api/leaderboard').json()['entries'][0]['score']==500


def test_completed_scorecard_compares_only_completed_daily_peers(client):
    client.get('/api/me')
    def play(move):
        r=client.post('/api/runs',json={'mode':'daily'}).json()
        for n in range(1,6):
            client.post(f"/api/runs/{r['id']}/next",json={})
            r=client.post(f"/api/runs/{r['id']}/submit",json={'round':n,'move':move}).json()
            if n<5:assert 'completion' not in r
        return r
    first=play('d2d4')
    assert first['completion']['community']['count']==0
    assert first['completion']['rounds'][0]=={'round':1,'played':'d4','best':'e4','points':99,'grade':'Excellent'}
    client.post('/api/logout',json={});client.get('/api/me')
    second=play('e2e4')
    assert second['completion']['community']=={'count':1,'below':1,'tied':0,'scores':{'495':1}}
    assert second['completion']['record']=={'played':1,'average':500,'best':500,'streak':1}
    assert client.get('/api/me').json()['daily_progress']['id']==second['id']
    client.post('/api/logout',json={});client.get('/api/me')
    third=play('e2e4')
    assert third['completion']['community']['count']==2
    assert third['completion']['community']['below']==1
    assert third['completion']['community']['tied']==1
