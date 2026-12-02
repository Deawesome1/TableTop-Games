"""Read-only explanation audit using real Stockfish searches.

Examples:
  python -m bestmove.benchmark --positions 12 --depth 8 --deeper 10
  python -m bestmove.benchmark --stored --positions 80 --depth 14 --deeper 16
"""
import argparse, json, random, os, shutil, time
from collections import Counter
from pathlib import Path
import chess
import chess.engine
from . import core
from .prepare import candidates, analyse
from .explain import explain, coach_text

def verify_line(board, entry, facts):
    b=board.copy(stack=False); color=b.turn
    values={'p':1,'n':3,'b':3,'r':5,'q':9,'k':0}
    def balance():
        return sum(values[p.symbol().lower()]*(1 if p.color==color else -1) for p in b.piece_map().values())
    baseline=balance()
    assert len(facts['steps'])==len(entry['pv'][:10])
    for step, expected in zip(facts['steps'],entry['pv'][:10]):
        move=chess.Move.from_uci(expected['uci'])
        assert move in b.legal_moves
        assert step['san']==b.san(move)==expected['san']
        assert step['side']==('you' if b.turn==color else 'opponent')
        assert step['piece']==chess.piece_name(b.piece_type_at(move.from_square))
        captured=chess.PAWN if b.is_en_passant(move) else b.piece_type_at(move.to_square)
        assert step['capture']==(chess.piece_name(captured) if captured else None)
        assert step['castle']==b.is_castling(move)
        assert step['promotion']==(chess.piece_name(move.promotion) if move.promotion else None)
        old_attacks=set(b.attacks(move.from_square))
        b.push(move)
        assert step['check']==b.is_check() and step['mate']==b.is_checkmate()
        assert step['material_change']==balance()-baseline
        assert b.fen()==expected['fen']
        for threat in step.get('new_attacks',[]):
            square=chess.parse_square(threat['square'])
            assert square in b.attacks(move.to_square) and square not in old_attacks
            victim=b.piece_at(square)
            assert victim and victim.color!=color and chess.piece_name(victim.piece_type)==threat['piece']

def audit(board, analysis):
    assert set(x['uci'] for x in analysis)==set(m.uci() for m in board.legal_moves)
    grades=Counter(); examples=[]; questions=0; unknown=0
    for entry in analysis:
        report=explain(board.fen(),analysis,entry['uci'])
        verify_line(board,entry,report['chosen'])
        assert report['grade']==core.move_grade(analysis[0],entry)
        assert report['expected_loss']==core.expected_loss(analysis[0],entry)
        assert report['summary'] and report['humanized']
        assert len(report['summary'].split())<=190 and len(report['humanized'].split())<=400
        assert analysis[0]['san'] in report['summary']
        assert entry['san'] in report['summary']
        assert 'None' not in report['summary'] and 'None' not in report['humanized']
        for lesson in report['lesson']:
            stored=next(m for m in analysis if m['uci']==lesson['uci'])
            assert 1<=lesson['pivot']<=lesson['through']<=len(lesson['steps'])
            assert len(lesson['steps'])==len(stored['pv'][:10])
            replay=board.copy(stack=False)
            for step,pv in zip(lesson['steps'],stored['pv']):
                move=replay.parse_uci(step['uci'])
                assert move in replay.legal_moves and step['uci']==pv['uci'] and step['san']==replay.san(move)
                assert step['text'] and step['focus']
                assert all(chess.parse_square(s) in chess.SQUARES for s in step['focus'])
                if replay.is_en_passant(move):
                    assert step['capture_square']==chess.square_name(chess.square(chess.square_file(move.to_square),chess.square_rank(move.from_square)))
                elif replay.is_capture(move):
                    assert step['capture_square']==chess.square_name(move.to_square)
                else:
                    assert step['capture_square'] is None
                replay.push(move)
                assert replay.fen()==pv['fen']
                assert step['check']==replay.is_check() and step['mate']==replay.is_checkmate()
        grades[report['grade']]+=1
        unknown+=int('do not establish' in report['summary'] or 'does not establish' in report['summary'])
        for question in ('Why was this better?','Did I lose material?','What was the reply?','Was there a tactic?'):
            result=coach_text(report,question)
            assert result['text'] and set(result['evidence_ids'])<= {e['id'] for e in report['evidence']}
            questions+=1
        if entry is analysis[0] or entry is analysis[-1] or (len(examples)<2 and report['grade']=='Excellent'):
            examples.append({'fen':board.fen(),'move':entry['san'],'grade':report['grade'],'summary':report['summary'],'humanized':report['humanized'],'lesson':report['lesson']})
    assert grades['Best move']==1
    timeout=explain(board.fen(),analysis,None)
    assert timeout['grade']=='Time expired' and timeout['summary']
    return grades,questions,unknown,examples

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--positions',type=int,default=12)
    p.add_argument('--depth',type=int,default=8)
    p.add_argument('--deeper',type=int,default=10)
    p.add_argument('--stored',action='store_true')
    p.add_argument('--seed',type=int,default=42)
    p.add_argument('--output',type=Path)
    args=p.parse_args()
    if not 1<=args.positions<=500 or not 4<=args.depth<args.deeper<=25: p.error('Invalid audit bounds')
    start=time.monotonic()
    if args.stored:
        db=core.connect()
        try: sample=[(chess.Board(r['fen']),json.loads(r['analysis']),r['engine']) for r in db.execute('SELECT fen,analysis,engine FROM positions')]
        finally: db.close()
    else:
        sample=[(b,None,None) for b,_ in candidates([core.ROOT/'data'/'starter.pgn'],100)]
        # Targeted edge cases in addition to real-game positions.
        specials=['4k3/8/8/3q4/4P3/8/8/4K3 w - - 0 1','4k3/8/8/8/3pP3/8/8/4K3 b - e3 0 1','4k3/P7/8/8/8/8/8/4K3 w - - 0 1','r3k2r/8/8/8/8/8/8/R3K2R b KQkq - 0 1','7k/5Q2/6K1/8/8/8/8/8 w - - 0 1']
    random.Random(args.seed).shuffle(sample)
    sample=sample[:args.positions]
    if not args.stored: sample=[(chess.Board(f),None,None) for f in specials]+sample
    if not sample: raise SystemExit('No positions to audit')
    totals=Counter(); questions=unknown=changed=0; examples=[]; disagreements=[]
    path=os.environ.get('STOCKFISH_PATH') or shutil.which('stockfish') or '/usr/games/stockfish'
    with chess.engine.SimpleEngine.popen_uci(path) as engine:
        engine.configure({'Threads':1,'Hash':64})
        if 'UCI_ShowWDL' in engine.options: engine.configure({'UCI_ShowWDL':True})
        for i,(board,stored,metadata) in enumerate(sample):
            analysis=stored or analyse(engine,board,args.depth)
            grades,q,u,ex=audit(board,analysis)
            totals.update(grades);questions+=q;unknown+=u;examples.extend(ex)
            # A deeper single-PV search is a sensitivity check, not ground truth.
            deep=engine.analyse(board,chess.engine.Limit(depth=args.deeper))
            top=deep['pv'][0].uci()
            if top!=analysis[0]['uci']:
                changed+=1
                disagreements.append({'fen':board.fen(),'stored':analysis[0]['san'],'deeper':board.san(deep['pv'][0]),'metadata':metadata})
            print(f'{i+1}/{len(sample)}: {len(analysis)} legal moves, {grades["Best move"]} top label',flush=True)
        result={'engine':engine.id.get('name'),'positions':len(sample),'responses':sum(totals.values()),'timeout_responses':len(sample),'coach_responses':questions,'grades':dict(totals),'explicit_uncertainty':unknown,'deeper_top_changed':changed,'deeper_depth':args.deeper,'source':'stored' if args.stored else 'starter PGN plus edge cases','elapsed_seconds':round(time.monotonic()-start,2),'disagreements':disagreements,'examples':examples,'limitations':'Checks legal replay, structured facts, labels and output bounds. Does not prove prose quality, unique optimality or strategic causation.'}
    if args.output:
        args.output.parent.mkdir(parents=True,exist_ok=True)
        args.output.write_text(json.dumps(result,indent=2,ensure_ascii=False)+'\n')
    print(json.dumps({k:v for k,v in result.items() if k not in ('examples','disagreements')},indent=2))
if __name__=='__main__': main()
