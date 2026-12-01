"""Prepare immutable engine-ranked positions offline, from real game PGNs."""
import argparse, hashlib, json, random, shutil, os, csv, bz2
from pathlib import Path
import chess
import chess.pgn
import chess.engine
from . import core


def candidates(paths, max_games):
    for path in paths:
        with open(path, encoding='utf-8-sig', errors='replace') as file:
            for _ in range(max_games):
                game=chess.pgn.read_game(file)
                if game is None: break
                if game.errors or game.headers.get('Variant','Standard') not in ('Standard','Chess'): continue
                board=game.board()
                if board.chess960 or type(board) is not chess.Board: continue
                for move in game.mainline_moves():
                    if board.ply()>=12 and not board.is_repetition(2) and board.halfmove_clock<80 and board.is_valid() and not board.is_game_over() and board.legal_moves.count()>=3 and board.ply()%3==0:
                        source={'white':game.headers.get('White','?'),'black':game.headers.get('Black','?'),'event':game.headers.get('Event','?'),'date':game.headers.get('Date','?'),'site':game.headers.get('Site','?'),'played':board.san(move),'ply':board.ply()}
                        yield board.copy(stack=False),source
                    board.push(move)


def puzzle_candidates(paths, max_rows):
    """CC0 Lichess CSV; apply the setup move before publishing the FEN."""
    for path in paths:
        opener=bz2.open if path.suffix=='.bz2' else open
        with opener(path,'rt',encoding='utf-8',newline='') as file:
            for i,r in enumerate(csv.DictReader(file)):
                if i>=max_rows: break
                try:
                    if not 800<=int(r['Rating'])<=2600 or int(r['Popularity'])<50: continue
                    b=chess.Board(r['FEN']); sequence=r['Moves'].split(); b.push_uci(sequence[0]); actual=b.parse_uci(sequence[1])
                    if not b.is_valid() or b.is_game_over() or b.legal_moves.count()<3: continue
                    source={'white':'Lichess','black':'puzzle '+r['PuzzleId'],'date':'CC0 puzzle','played':b.san(actual),'ply':b.ply(),'rating':int(r['Rating']),'themes':r['Themes'],'url':'https://lichess.org/training/'+r['PuzzleId']}
                    yield b,source
                except (KeyError,ValueError,IndexError): continue

def quality(analysis):
    best=analysis[0]
    scores=[core.points(best,m) for m in analysis]
    # Require meaningful decisions rather than uniformly winning or losing moves.
    return len(scores)>=3 and min(scores)<=75 and sum(s>=95 for s in scores)<=max(2,len(scores)//2)

def analyse(engine, board, depth):
    infos=engine.analyse(board,chess.engine.Limit(depth=depth),multipv=board.legal_moves.count())
    moves=[]
    for info in infos:
        pv=info['pv']; score=info['score'].pov(board.turn)
        replay=board.copy(stack=False); steps=[]
        for move in pv[:10]:
            san=replay.san(move); replay.push(move)
            steps.append({'san':san,'fen':replay.fen(),'uci':move.uci()})
        moves.append({'uci':pv[0].uci(),'san':board.san(pv[0]),'cp':score.score(),'mate':score.mate(),'expectation':(info['wdl'].pov(board.turn) if 'wdl' in info else score.wdl(model='sf',ply=board.ply())).expectation(),'pv':steps,'sort':score.score(mate_score=1000000)})
    if {x['uci'] for x in moves}!={m.uci() for m in board.legal_moves}: raise RuntimeError('Engine did not return every legal move')
    moves.sort(key=lambda x:(-x['sort'],x['uci']))
    for x in moves: x.pop('sort')
    return moves


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--pgn',type=Path,nargs='+',default=[core.ROOT/'data'/'starter.pgn'])
    parser.add_argument('--puzzles',type=Path,nargs='*',default=[],help='Lichess CSV or CSV.bz2')
    parser.add_argument('--max-puzzles',type=int,default=5000)
    parser.add_argument('--verify',action='store_true',help='Reject positions whose high-scoring moves change at depth +2')
    parser.add_argument('--limit',type=int,default=32,help='Maximum new analyzed positions')
    parser.add_argument('--depth',type=int,default=14)
    parser.add_argument('--max-games',type=int,default=300)
    parser.add_argument('--seed',type=int,default=42)
    parser.add_argument('--engine',default=os.environ.get('STOCKFISH_PATH') or shutil.which('stockfish') or '/usr/games/stockfish')
    args=parser.parse_args()
    if not 1<=args.limit<=10000 or not 8<=args.depth<=30: parser.error('Invalid limit/depth')
    core.init()
    pool={}
    from itertools import chain
    for board,source in chain(candidates(args.pgn,args.max_games),puzzle_candidates(args.puzzles,args.max_puzzles)):
        ident=hashlib.sha256(' '.join(board.fen().split()[:4]).encode()).hexdigest()[:24]
        pool.setdefault(ident,(board,source))
    with core.tx() as db:
        existing={r[0] for r in db.execute('SELECT id FROM positions')}
        engines={r[0] for r in db.execute('SELECT DISTINCT engine FROM positions')}
    ids=list(set(pool)-existing); ids.sort(); random.Random(args.seed).shuffle(ids)
    if not ids: print('No new positions.'); return
    with chess.engine.SimpleEngine.popen_uci(args.engine) as engine:
        engine.configure({'Threads':1,'Hash':128})
        if 'UCI_ShowWDL' in engine.options: engine.configure({'UCI_ShowWDL':True})
        version=f"{engine.id.get('name','Stockfish')} | depth {args.depth+(2 if args.verify else 0)} | all roots | verified={args.verify} | v2"
        if engines and engines!={version}: raise SystemExit('Existing pool uses different engine settings. Use a separate database for a new ranking pool.')
        accepted=0
        for ident in ids:
            if accepted>=args.limit: break
            board,source=pool[ident]
            analysis=analyse(engine,board,args.depth)
            if not quality(analysis): continue
            if args.verify:
                deeper=analyse(engine,board,args.depth+2)
                first={m['uci'] for m in analysis if core.points(analysis[0],m)>=95}
                second={m['uci'] for m in deeper if core.points(deeper[0],m)>=95}
                if first!=second or not quality(deeper): continue
                analysis=deeper
            with core.tx() as db:
                db.execute('INSERT OR IGNORE INTO positions VALUES(?,?,?,?,?)',(ident,board.fen(),json.dumps(source),json.dumps(analysis),version))
            accepted+=1
            print(f'{accepted}/{args.limit} {source["white"]} – {source["black"]} | {board.fullmove_number} | {analysis[0]["san"]}',flush=True)
    with core.tx() as db: print(f'Accepted {accepted}; daily pool {len(core.pool_ids(db,True))}; practice pool {len(core.pool_ids(db,False))}.')
    print('Start the web server; at least five unused daily positions are required.')

if __name__=='__main__': main()
