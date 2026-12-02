import chess
from bestmove.explain import explain, coach_text, facts_for_line, intent
from bestmove.nlp import coach

def entry(board, line, expectation, mate=None):
    b=board.copy(); pv=[]
    for uci in line:
        m=b.parse_uci(uci); san=b.san(m); b.push(m); pv.append({'uci':uci,'san':san,'fen':b.fen()})
    return {'uci':line[0],'san':pv[0]['san'],'cp':100,'mate':mate,'expectation':expectation,'pv':pv}

def test_legal_reply_and_material():
    b=chess.Board('4k3/8/8/3q4/4P3/8/8/4K3 w - - 0 1')
    good=entry(b,['e4d5','e8d7'],.9)
    bad=entry(b,['e1f1','d5e4'],.2)
    report=explain(b.fen(),[good,bad],bad['uci'])
    assert report['score']<100
    assert report['best']['steps'][0]['capture']=='queen'
    assert report['chosen']['steps'][1]['capture']=='pawn'
    assert report['chosen']['steps'][1]['side']=='opponent'
    assert report['chosen']['steps'][1]['material_change']==-1
    assert any(e['id']=='material-compare' for e in report['evidence'])
    response=coach_text(report,'Did I lose material?')
    assert response['focus']=='material'
    assert 'queen' in response['text'] and 'pawn' in response['text']

def test_equal_alternatives():
    b=chess.Board()
    good=entry(b,['e2e4','e7e5'],.51)
    other=entry(b,['d2d4','d7d5'],.505)
    r=explain(b.fen(),[good,other],other['uci'])
    assert r['score']==100
    assert 'effectively equivalent' in r['evidence'][0]['text']
    assert 'no need to invent a mistake' in r['evidence'][0]['text']

def test_castling_and_en_passant():
    b=chess.Board('r3k2r/8/8/8/8/8/8/R3K2R w KQkq - 0 1')
    e=entry(b,['e1g1'],.7)
    assert facts_for_line(b,e)['steps'][0]['castle']
    b=chess.Board('4k3/8/8/3pP3/8/8/8/4K3 w - d6 0 1')
    e=entry(b,['e5d6'],.7)
    assert facts_for_line(b,e)['steps'][0]['capture']=='pawn'

def test_timeout_and_model_disabled(monkeypatch):
    monkeypatch.delenv('BESTMOVE_NLP_URL',raising=False)
    b=chess.Board()
    r=explain(b.fen(),[entry(b,['e2e4','e7e5'],.5)],None)
    assert r['chosen'] is None and r['score']==0
    assert coach(r,'What should I play?')['model_enabled'] is False

def test_illegal_pv_not_repeated():
    b=chess.Board()
    e=entry(b,['e2e4'],.5)
    e['pv'].append({'uci':'e7e2','san':'fake'})
    assert len(facts_for_line(b,e)['steps'])==1


def test_best_explains_concrete_chess_features():
    b=chess.Board()
    good=entry(b,['g1f3','g8f6'],.55)
    other=entry(b,['a2a3','e7e5'],.4)
    r=explain(b.fen(),[good,other],good['uci'])
    assert r['grade']=='Best move'
    assert 'knight' in r['summary'] and 'f3' in r['summary']
    assert 'knight moves from g1 to f3' in r['humanized']
    assert 'd4' in r['humanized'] or 'e5' in r['humanized']

def test_blunder_explains_both_choices():
    b=chess.Board('4k3/8/8/3q4/4P3/8/8/4K3 w - - 0 1')
    good=entry(b,['e4d5','e8d7'],.9)
    bad=entry(b,['e1f1','d5e4'],.2)
    r=explain(b.fen(),[good,bad],bad['uci'])
    assert r['grade']=='Blunder'
    assert 'captures your pawn' in r['summary']
    assert 'captures their queen on d5' in r['humanized']
    assert 'captures your pawn on e4' in r['humanized']

def test_equal_grade_is_not_best():
    b=chess.Board()
    a=entry(b,['e2e4','e7e5'],.51)
    c=entry(b,['d2d4','d7d5'],.51)
    r=explain(b.fen(),[a,c],c['uci'])
    assert r['grade']=='Excellent'
    assert 'no clear mistake' in r['summary']


def test_mistake_and_inaccuracy_do_not_inherit_legacy_score_labels():
    b=chess.Board()
    a=entry(b,['e2e4','e7e5'],.8)
    c=entry(b,['d2d4','d7d5'],.52)
    r=explain(b.fen(),[a,c],c['uci'])
    assert r['grade']=='Mistake' and abs(r['expected_loss']-28)<1e-6
    assert r['score']<35
    assert 'mistake' in r['evidence'][0]['text'].lower()


def test_lesson_replays_exact_pieces_squares_and_material():
    b=chess.Board('4k3/8/8/3q4/4P3/8/8/4K3 w - - 0 1')
    good=entry(b,['e4d5','e8d7'],.9)
    bad=entry(b,['e1f1','d5e4'],.2)
    r=explain(b.fen(),[good,bad],bad['uci'])
    assert [x['label'] for x in r['lesson']]==['Your move','Best move']
    played,best=r['lesson']
    assert played['steps'][1]['san']=='Qxe4'
    assert 'queen captures your pawn on e4' in played['steps'][1]['text']
    assert 'e4' in played['steps'][1]['focus']
    assert 'queen on d5' in best['steps'][0]['text']
    assert best['steps'][0]['material_change']==9
    assert '90.0%' in r['summary'] and '20.0%' in r['summary']

def test_lesson_names_queen_exchange_and_en_passant_square():
    b=chess.Board('4k3/8/8/3q4/4Q3/8/8/4K3 w - - 0 1')
    # A queen trade is demonstrated only when both queens are actually captured.
    b=chess.Board('4k3/8/2p5/3q4/4Q3/8/8/4K3 w - - 0 1')
    good=entry(b,['e4d5','c6d5'],.5)
    r=explain(b.fen(),[good],good['uci'])
    assert 'both queens have come off' in r['humanized']
    assert 'queen on d5' in r['humanized']
    b=chess.Board('4k3/8/8/3pP3/8/8/8/4K3 w - d6 0 1')
    good=entry(b,['e5d6'],.7)
    r=explain(b.fen(),[good],good['uci'])
    assert r['lesson'][0]['steps'][0]['capture_square']=='d5'
    assert 'pawn on d5' in r['humanized']

def test_lesson_does_not_invent_player_intent_or_forced_reply():
    b=chess.Board()
    a=entry(b,['g1f3','g8f6'],.55)
    c=entry(b,['a2a3','e7e5'],.4)
    r=explain(b.fen(),[a,c],c['uci'])
    assert 'a3' in r['summary'] and 'Nf3' in r['summary']
    assert 'not the only possible responses' in r['humanized']
    assert 'you intended' not in r['humanized'].lower()
    assert 'you were thinking' not in r['humanized'].lower()
