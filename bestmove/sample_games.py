"""Stream a bounded prefix of a public Lichess game archive; never download the full dump."""
import argparse
import io
import subprocess
from pathlib import Path
import chess.pgn

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--month',default='2025-11')
    p.add_argument('--games',type=int,default=350)
    p.add_argument('--output',type=Path,default=Path('/app/runtime/everyday.pgn'))
    args=p.parse_args()
    import re
    if not re.fullmatch(r'20\d{2}-(0[1-9]|1[0-2])',args.month) or not 10<=args.games<=5000: p.error('Invalid month or game count')
    url=f'https://database.lichess.org/standard/lichess_db_standard_rated_{args.month}.pgn.zst'
    args.output.parent.mkdir(parents=True,exist_ok=True)
    temp=args.output.with_suffix('.tmp')
    with subprocess.Popen(['curl','-fLsS','--connect-timeout','15','--max-time','180',url],stdout=subprocess.PIPE) as download:
        # Do not use --max-filesize here: the archive is large but streaming stops after enough games.
        decoder=subprocess.Popen(['zstd','-dc'],stdin=download.stdout,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL)
        download.stdout.close()
        count=0
        try:
            with io.TextIOWrapper(decoder.stdout,encoding='utf-8',errors='replace') as stream, temp.open('w',encoding='utf-8') as out:
                for _ in range(args.games*30):
                    game=chess.pgn.read_game(stream)
                    if game is None: break
                    h=game.headers
                    try: ratings=[int(h[k]) for k in ('WhiteElo','BlackElo')]
                    except (KeyError,ValueError): continue
                    if game.errors or any(h.get(k) for k in ('WhiteTitle','BlackTitle')) or not all(1000<=r<=1800 for r in ratings) or abs(ratings[0]-ratings[1])>350: continue
                    if not any(x in h.get('Event','').lower() for x in ('rapid','blitz','classical')): continue
                    print(game.accept(chess.pgn.StringExporter(headers=True,variations=False,comments=False)),end='\n\n',file=out)
                    count+=1
                    if count>=args.games: break
        finally:
            for proc in (decoder,download):
                if proc.poll() is None: proc.terminate()
            for proc in (decoder,download):
                try: proc.wait(timeout=5)
                except subprocess.TimeoutExpired: proc.kill();proc.wait()
        if count<10:
            temp.unlink(missing_ok=True)
            raise SystemExit('Insufficient games obtained; check network access.')
    temp.replace(args.output)
    print(f'Saved {count} actual rated human games to {args.output}')

if __name__=='__main__': main()
