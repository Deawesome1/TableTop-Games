"""Local operator tool. No public HTTP mutation endpoint."""
import argparse
from datetime import date,timedelta
from . import core

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action',choices=['status','refresh'])
    parser.add_argument('--tomorrow',action='store_true',help='Target tomorrow instead of today.')
    args=parser.parse_args()
    core.init()
    with core.tx() as db:
        edition=core.today()
        if args.tomorrow:edition=(date.fromisoformat(edition)+timedelta(days=1)).isoformat()
        if args.action=='refresh':
            try: ids=core.refresh_daily(db,edition)
            except ValueError as exc: raise SystemExit(str(exc))
            print(f'Canonical five boards prepared for {edition}: {len(ids)}')
        else:
            row=db.execute('SELECT positions FROM daily WHERE day=?',('everyday:'+edition,)).fetchone()
            print(f'Edition {edition}: '+('assigned' if row else 'not yet assigned'))
        from datetime import datetime
        print('Next reset: '+datetime.fromtimestamp(core.daily_reset_at(edition),core.DAILY_ZONE).isoformat())
if __name__=='__main__':main()
