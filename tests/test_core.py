import json
import time
import pytest
from bestmove import core

@pytest.fixture
def db(tmp_path,monkeypatch):
    monkeypatch.setattr(core,'DB',tmp_path/'test.db'); core.init()
    with core.tx() as db:
        for i in range(40): db.execute('INSERT INTO positions VALUES(?,?,?,?,?)',(str(i),'fen','{}','[]','test'))
    return core.DB

def test_password():
    p=core.password_hash('correct horse battery staple')
    assert core.verify_password('correct horse battery staple',p)
    assert not core.verify_password('wrong',p)
    assert p!=core.password_hash('correct horse battery staple')

def test_score():
    best={'uci':'a','expectation':.7,'mate':None}
    assert core.points(best,best)==100
    assert core.points(best,{'uci':'b','expectation':.698,'mate':None})==99
    assert core.points(best,{'uci':'b','expectation':.5,'mate':None})==42
    assert core.points({'uci':'a','expectation':1,'mate':2},{'uci':'b','expectation':1,'mate':None})<100

def test_daily(db):
    with core.tx() as c:
        a=core.daily_ids(c,'2026-12-01'); assert len(set(a))==5
    with core.tx() as c: assert core.daily_ids(c,'2026-12-01')==a

def test_timeout_and_idempotence(db):
    with core.tx() as c:
        c.execute('UPDATE positions SET analysis=? WHERE id=?',(json.dumps([{'uci':'a','expectation':1,'mate':None}]),'0'))
        c.execute('INSERT INTO users VALUES(?,?,?,?)',('u','tester',None,0))
        c.execute('INSERT INTO runs VALUES(?,?,?,?,?,?,?,NULL)',('r','u','solo',1,'day',1,0))
        c.execute('INSERT INTO rounds(run_id,n,position_id,started,deadline) VALUES(?,?,?,?,?)',('r',1,'0',100,125))
        run=c.execute('SELECT * FROM runs').fetchone(); row=c.execute('SELECT * FROM rounds').fetchone()
        with pytest.raises(ValueError): core.finish_round(c,run,row,None,110)
        core.finish_round(c,run,row,'a',125)
        row=c.execute('SELECT * FROM rounds').fetchone(); assert row['points']==0 and row['elapsed']==25
        core.finish_round(c,run,row,'a',110); assert c.execute('SELECT points FROM rounds').fetchone()[0]==0
        assert c.execute('SELECT finished FROM runs').fetchone()[0]==125

def test_session(db):
    with core.tx() as c:
        c.execute('INSERT INTO users VALUES(?,?,?,?)',('u','tester',None,0)); token=core.new_session(c,'u')
        assert core.session(c,token)['id']=='u'; assert not core.session(c,'wrong')
        assert c.execute('SELECT token FROM sessions').fetchone()[0]!=token
        c.execute('UPDATE sessions SET expires=?',(time.time()-1,)); assert not core.session(c,token)

def test_disjoint_and_no_repeat(db):
    with core.tx() as c:
        a=core.daily_ids(c,'2026-12-01');b=core.daily_ids(c,'2026-12-02')
        assert set(a).isdisjoint(b)
        assert set(a+b).isdisjoint(core.pool_ids(c,False))
        assert set(core.pool_ids(c,True)).isdisjoint(core.pool_ids(c,False))

def test_streak():
    assert core.streak(['2026-11-29','2026-11-30'],'2026-12-01')==2
    assert core.streak(['2026-11-29'],'2026-12-01')==0

def test_community_counts(db):
    with core.tx() as c:
        for i,mode,move in [(1,'solo','e2e4'),(2,'solo','d2d4'),(3,'practice','e2e4')]:
            u=str(i);c.execute('INSERT INTO users VALUES(?,?,?,?)',(u,None,None,0))
            c.execute('INSERT INTO runs VALUES(?,?,?,?,?,?,?,NULL)',(u,u,mode,0,'2026-12-01',5,0))
            c.execute('INSERT INTO rounds VALUES(?,?,?,?,?,?,?,?)',(u,1,'0',0,None,move,100,10))
        run=c.execute("SELECT * FROM runs WHERE id='1'").fetchone(); row=c.execute("SELECT * FROM rounds WHERE run_id='1'").fetchone()
        assert core.distribution(c,run,row)=={'total':2,'counts':{'e2e4':1,'d2d4':1},'provisional':True}


def test_grades():
    assert [core.grade(x) for x in [0,35,70,85,95,100]]==['Blunder','Inaccuracy','Okay','Good','Great','Excellent']
    assert core.grade(0,False)=='Time expired'
    assert core.grade(100,is_best=True)=='Best move'

def test_everyday_excludes_legacy(db):
    with core.tx() as c:
        assert core.pool_ids(c,True,True)==[]
        c.execute("UPDATE positions SET source=?", (json.dumps({'pool':'everyday'}),))
        a=core.daily_ids(c,'2026-12-01',True)
        assert len(a)==5 and set(a).isdisjoint(core.pool_ids(c,False,True))
        assert core.daily_ids(c,'2026-12-01',True)==a


def test_expected_result_grading_boundaries():
    best={'uci':'a','expectation':.9,'mate':None}
    for loss,expected in [(0,'Excellent'),(.99,'Excellent'),(1,'Great'),(3,'Good'),(6,'Okay'),(10,'Inaccuracy'),(19.99,'Inaccuracy'),(20,'Mistake'),(29.99,'Mistake'),(30,'Blunder'),(60,'Blunder')]:
        other={'uci':'b','expectation':.9-loss/100,'mate':None}
        assert core.move_grade(best,other)==expected
        assert core.expected_loss(best,other)==pytest.approx(loss)
    assert core.move_grade(best,best)=='Best move'
    assert core.move_grade(best,None)=='Time expired'
    mate={'uci':'a','expectation':1.,'mate':2}
    assert core.move_grade(mate,{'uci':'b','expectation':.99,'mate':None})=='Great'
    assert core.move_grade(mate,{'uci':'b','expectation':1.,'mate':3})=='Excellent'
    # Existing competition totals remain unchanged.
    assert core.points(best,{'uci':'b','expectation':.7,'mate':None})==42

def test_eastern_midnight_and_dst():
    from datetime import datetime
    def ts(s):return datetime.fromisoformat(s).timestamp()
    assert core.today(ts('2026-12-02T04:59:59+00:00'))=='2026-12-01'
    assert core.today(ts('2026-12-02T05:00:00+00:00'))=='2026-12-02'
    assert core.daily_reset_at('2026-12-01')==ts('2026-12-02T05:00:00+00:00')
    assert core.daily_reset_at('2026-07-01')==ts('2026-07-02T04:00:00+00:00')
    assert core.daily_reset_at('2026-03-08')-core.daily_reset_at('2026-03-07')==23*3600
    assert core.daily_reset_at('2026-11-01')-core.daily_reset_at('2026-10-31')==25*3600

def test_owner_prepare_preserves_original_boards(db,monkeypatch):
    monkeypatch.setattr(core,'today',lambda:'2026-12-01')
    with core.tx() as c:
        c.execute("UPDATE positions SET source=?", (json.dumps({'pool':'everyday'}),))
        first=core.daily_ids(c,'2026-12-01',True)
        deadline=core.daily_reset_at()
        assert core.refresh_daily(c)==first
        assert core.daily_reset_at()==deadline
        c.execute('INSERT INTO users VALUES(?,?,?,?)',('u',None,None,0))
        c.execute('INSERT INTO runs VALUES(?,?,?,?,?,?,?,NULL)',('r','u','daily',1,'2026-12-01',5,0))
        assert core.refresh_daily(c)==first

def test_legacy_full_score_correction_is_idempotent(db):
    with core.tx() as c:
        c.execute('UPDATE positions SET analysis=?',(json.dumps([{'uci':'a','expectation':.8},{'uci':'b','expectation':.8}]),))
        c.execute('INSERT INTO users VALUES(?,?,?,?)',('u',None,None,0))
        c.execute('INSERT INTO runs VALUES(?,?,?,?,?,?,?,NULL)',('r','u','daily',1,'2026-12-01',5,0))
        for n,move,points in [(1,'a',100),(2,'b',100),(3,None,0),(4,'b',42)]:
            c.execute('INSERT INTO rounds VALUES(?,?,?,?,?,?,?,?)',('r',n,'0',0,None,move,points,0))
    for _ in range(2):
        core.init()
        with core.tx() as c:
            assert [r[0] for r in c.execute("SELECT points FROM rounds ORDER BY n")]==[100,99,0,42]
