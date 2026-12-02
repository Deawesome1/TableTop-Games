"""Storage, timing and scoring. No engine dependency in this module."""
import hashlib
import hmac
import os
import random
import secrets
import sqlite3
import time
import json
from contextlib import contextmanager
from pathlib import Path
from datetime import date, datetime, time as wall_time, timedelta, timezone
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
DB = Path(os.environ.get('BESTMOVE_DB', ROOT / 'runtime' / 'bestmove-v02.db'))
ROUNDS = 5
SECONDS = 25
INTRO_SECONDS = 2.4
SESSION_TTL = 30 * 86400

SCHEMA = '''
CREATE TABLE IF NOT EXISTS positions(id TEXT PRIMARY KEY, fen TEXT NOT NULL, source TEXT NOT NULL, analysis TEXT NOT NULL, engine TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS users(id TEXT PRIMARY KEY, username TEXT UNIQUE COLLATE NOCASE, password TEXT, created REAL NOT NULL);
CREATE TABLE IF NOT EXISTS sessions(token TEXT PRIMARY KEY, user_id TEXT NOT NULL REFERENCES users(id), expires REAL NOT NULL);
CREATE TABLE IF NOT EXISTS daily(day TEXT PRIMARY KEY, positions TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS runs(id TEXT PRIMARY KEY, user_id TEXT NOT NULL REFERENCES users(id), mode TEXT NOT NULL, timed INTEGER NOT NULL, day TEXT, total INTEGER, created REAL NOT NULL, finished REAL);
CREATE UNIQUE INDEX IF NOT EXISTS daily_once ON runs(user_id,day) WHERE mode='solo';
CREATE UNIQUE INDEX IF NOT EXISTS daily_timed_once ON runs(user_id,day) WHERE mode='daily';
CREATE TABLE IF NOT EXISTS rounds(run_id TEXT NOT NULL REFERENCES runs(id), n INTEGER NOT NULL, position_id TEXT NOT NULL REFERENCES positions(id), started REAL NOT NULL, deadline REAL, move TEXT, points INTEGER, elapsed REAL, PRIMARY KEY(run_id,n));
CREATE TABLE IF NOT EXISTS chess_rooms(id TEXT PRIMARY KEY, white_id TEXT NOT NULL REFERENCES users(id), black_id TEXT REFERENCES users(id), moves TEXT NOT NULL DEFAULT '[]', created REAL NOT NULL, updated REAL NOT NULL, status TEXT NOT NULL DEFAULT 'waiting');
CREATE TABLE IF NOT EXISTS auth_limits(key TEXT PRIMARY KEY, start REAL NOT NULL, attempts INTEGER NOT NULL);
CREATE INDEX IF NOT EXISTS runs_user ON runs(user_id,created);
CREATE INDEX IF NOT EXISTS rounds_position ON rounds(position_id);
'''

def connect(path=None):
    path = Path(path or DB)
    path.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(path, timeout=15, isolation_level=None)
    db.row_factory = sqlite3.Row
    db.execute('PRAGMA foreign_keys=ON')
    db.execute('PRAGMA busy_timeout=15000')
    return db

def init(path=None):
    db = connect(path)
    try:
        db.execute('PRAGMA journal_mode=WAL')
        db.executescript(SCHEMA)
    finally: db.close()

@contextmanager
def tx():
    db=connect()
    try:
        db.execute('BEGIN IMMEDIATE')
        yield db
        db.commit()
    except BaseException:
        db.rollback()
        raise
    finally: db.close()

def uid(): return secrets.token_urlsafe(18)
def digest(token): return hashlib.sha256(token.encode()).hexdigest()
DAILY_ZONE = ZoneInfo('America/Indiana/Indianapolis')

def today(now=None):
    """Shared Eastern calendar date, independent of the browser and host timezone."""
    instant=datetime.fromtimestamp(time.time() if now is None else now, DAILY_ZONE)
    return instant.date().isoformat()

def daily_reset_at(edition=None):
    """Unix timestamp of the next local midnight (including DST transitions)."""
    tomorrow=date.fromisoformat(edition or today())+timedelta(days=1)
    return datetime.combine(tomorrow,wall_time.min,tzinfo=DAILY_ZONE).timestamp()

def password_hash(password, salt=None):
    salt = salt or secrets.token_bytes(16)
    value = hashlib.scrypt(password.encode(), salt=salt, n=2**14, r=8, p=1, dklen=32)
    return salt.hex() + ':' + value.hex()

def verify_password(password, stored):
    try: return hmac.compare_digest(password_hash(password, bytes.fromhex(stored.split(':')[0])), stored)
    except (ValueError, AttributeError): return False

def session(db, token):
    if not token: return None
    return db.execute('SELECT users.* FROM sessions JOIN users ON users.id=sessions.user_id WHERE token=? AND expires>?', (digest(token),time.time())).fetchone()

def new_session(db, user_id):
    token=secrets.token_urlsafe(32)
    db.execute('INSERT INTO sessions VALUES(?,?,?)',(digest(token),user_id,time.time()+SESSION_TTL))
    return token

def pool_ids(db, daily, everyday=False):
    # Stable disjoint pools; practice cannot expose any future daily answer.
    return [r['id'] for r in db.execute('SELECT id,source FROM positions ORDER BY id')
            if (not everyday or json.loads(r['source']).get('pool')=='everyday') and (int(hashlib.sha256(r['id'].encode()).hexdigest(),16)%3 != 0)==daily]

def daily_ids(db, day, everyday=False):
    if everyday: day='everyday:'+day
    row=db.execute('SELECT positions FROM daily WHERE day=?',(day,)).fetchone()
    if row: return json.loads(row[0])
    used={p for r in db.execute('SELECT positions FROM daily') for p in json.loads(r[0])}
    ids=[p for p in pool_ids(db,True,everyday) if p not in used]
    if len(ids)<ROUNDS: raise ValueError('Daily position bank exhausted. Prepare more positions; no repeats are published.')
    # Group by quality gap as a rough proxy, not a measured human difficulty.
    gaps={r['id']:100*(json.loads(r['analysis'])[0]['expectation']-json.loads(r['analysis'])[1]['expectation']) for r in db.execute('SELECT id,analysis FROM positions') if len(json.loads(r['analysis']))>=2}
    ids=random.SystemRandom().sample(ids,ROUNDS)
    ids.sort(key=lambda p:-gaps.get(p,0))
    db.execute('INSERT INTO daily VALUES(?,?)',(day,json.dumps(ids)))
    return ids

def refresh_daily(db, edition=None):
    """Owner-only replacement before any run exists. Never change the edition clock."""
    current=today()
    edition=edition or current
    if edition not in (current,(date.fromisoformat(current)+timedelta(days=1)).isoformat()):
        raise ValueError('Only today or tomorrow may be refreshed.')
    if db.execute("SELECT 1 FROM runs WHERE day=? AND mode IN ('daily','solo') LIMIT 1",(edition,)).fetchone():
        raise ValueError('This edition already has a run; its five boards cannot be replaced.')
    key='everyday:'+edition
    old=db.execute('SELECT positions FROM daily WHERE day=?',(key,)).fetchone()
    if old:
        # Retire rather than reuse the discarded boards; a surrounding transaction
        # rolls this back if the replacement bank has insufficient positions.
        used={p for r in db.execute('SELECT positions FROM daily') for p in json.loads(r[0])}
        if len(set(pool_ids(db,True,True))-used)<ROUNDS:
            raise ValueError('Not enough unused positions to replace this edition.')
        db.execute('UPDATE daily SET day=? WHERE day=?',('retired:'+edition+':'+uid(),key))
    return daily_ids(db,edition,True)

def points(best, candidate):
    """Expected-result loss in percentage points; one-point tie tolerance."""
    if best['uci']==candidate['uci']: return 100
    loss=max(0.0,100*(best['expectation']-candidate['expectation']))
    if best.get('mate') is not None and best['mate']>0 and not (candidate.get('mate') is not None and candidate['mate']>0):
        loss=max(loss,15)
    return max(0,min(100,round(100*2**(-max(0,loss-1)/15))))

def distribution(db, run, row):
    if run['mode'] not in ('solo','daily'): return None
    counts={r[0]:r[1] for r in db.execute("""SELECT q.move,COUNT(*) FROM rounds q JOIN runs r ON r.id=q.run_id
        WHERE r.mode=? AND r.day=? AND q.position_id=? AND q.move IS NOT NULL AND q.points IS NOT NULL
        GROUP BY q.move""",(run['mode'],run['day'],row['position_id']))}
    return {'total':sum(counts.values()),'counts':counts,'provisional':sum(counts.values())<20}

def streak(days, current):
    from datetime import date,timedelta
    completed={date.fromisoformat(d) for d in days}; d=date.fromisoformat(current)
    if d not in completed: d-=timedelta(days=1)
    n=0
    while d in completed: n+=1; d-=timedelta(days=1)
    return n

def finish_round(db, run, row, move, now):
    if row['points'] is not None: return
    if row['deadline'] is not None and now>=row['deadline']: move=None
    if move is None and (row['deadline'] is None or now<row['deadline']): raise ValueError('Round is not expired.')
    analysis=json.loads(db.execute('SELECT analysis FROM positions WHERE id=?',(row['position_id'],)).fetchone()[0])
    candidate=next((x for x in analysis if x['uci']==move),None)
    if move is not None and candidate is None: raise ValueError('Illegal move.')
    score=points(analysis[0],candidate) if candidate else 0
    elapsed=max(0, min(now,row['deadline'] or now)-row['started'])
    db.execute('UPDATE rounds SET move=?,points=?,elapsed=? WHERE run_id=? AND n=? AND points IS NULL',(move,score,elapsed,run['id'],row['n']))
    if run['total'] is not None and row['n']==run['total']:
        db.execute('UPDATE runs SET finished=? WHERE id=?',(now,run['id']))

def grade(score, submitted=True, *, is_best=False):
    if not submitted: return 'Time expired'
    if is_best: return 'Best move'
    if score>=98: return 'Excellent'
    if score>=95: return 'Great'
    if score>=85: return 'Good'
    if score>=70: return 'Okay'
    if score>=35: return 'Inaccuracy'
    return 'Blunder'


# Chess quality is deliberately independent of the legacy daily competition score.
# Expected result = P(win) + P(draw)/2, evaluated from the mover's perspective.
GRADE_THRESHOLDS=((1,'Excellent'),(3,'Great'),(6,'Good'),(10,'Okay'),(20,'Inaccuracy'),(30,'Mistake'))

def expected_loss(best,candidate):
    if candidate is None: return None
    return round(max(0.,min(100.,100*(best['expectation']-candidate['expectation']))),6)

def move_grade(best,candidate):
    if candidate is None: return 'Time expired'
    if candidate['uci']==best['uci']: return 'Best move'
    loss=expected_loss(best,candidate)
    for upper,label in GRADE_THRESHOLDS:
        if loss<upper: return label
    return 'Blunder'
