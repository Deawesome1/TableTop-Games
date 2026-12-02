"""Desktop and mobile fixed-board interaction smoke test, using real UI and a mocked game response."""
import json, subprocess, sys, tempfile, time, urllib.request, os
from pathlib import Path
from playwright.sync_api import sync_playwright, expect
from datetime import datetime, timezone, timedelta
from zoneinfo import ZoneInfo

ROOT=Path(__file__).resolve().parents[1]
ZONE=ZoneInfo('America/Indiana/Indianapolis')
EDITION=datetime.now(ZONE).date().isoformat()
def reset_at(day):
    return (datetime.fromisoformat(day+'T00:00:00').replace(tzinfo=ZONE)+timedelta(days=1)).timestamp()
FEN='rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1'
AFTER='rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq - 0 1'
AFTER_E4_E5='rnbqkbnr/pppp1ppp/8/4p3/4P3/8/PPPP1PPP/RNBQKBNR w KQkq - 0 2'
AFTER_D4='rnbqkbnr/pppppppp/8/8/3P4/8/PPP1PPPP/RNBQKBNR b KQkq - 0 1'
AFTER_D4_D5='rnbqkbnr/ppp1pppp/8/3p4/3P4/8/PPP1PPPP/RNBQKBNR w KQkq - 0 2'
def state(result=False):
    move={'uci':'e2e4','san':'e4','points':100,'grade':'Best move','cp':20,'mate':None,'expectation':.51,'pv':[{'uci':'e2e4','san':'e4','fen':AFTER},{'uci':'e7e5','san':'e5','fen':AFTER_E4_E5}]}
    other={'uci':'d2d4','san':'d4','points':98,'grade':'Excellent','cp':-180,'mate':None,'expectation':.505,'pv':[{'uci':'d2d4','san':'d4','fen':AFTER_D4},{'uci':'d7d5','san':'d5','fen':AFTER_D4_D5}]}
    return {'id':'ui','mode':'daily','timed':True,'total':5,'day':EDITION,'finished':False,'closed':False,'server_now':time.time(),'daily_reset_at':reset_at(EDITION),'score':100 if result else 0,'scores':[100] if result else [],'round':1,'fen':FEN,'turn':'White','deadline':time.time()+25,'legal':[] if result else ['e2e3','e2e4','d2d3','d2d4'],'result':{'points':100,'grade':'Best move','move':'e2e4','chosen':move,'rank':1,'moves':[move,other],'source':{'white':'A','black':'B','date':'2025','played':'e4'},'engine':'fixture','social':None} if result else None}
def main():
    with tempfile.TemporaryDirectory() as td:
        env={**os.environ,'BESTMOVE_DB':str(Path(td)/'db.sqlite')}
        server=subprocess.Popen([sys.executable,'-m','uvicorn','bestmove.app:app','--port','8769'],cwd=ROOT,env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        try:
            for _ in range(100):
                try:
                    urllib.request.urlopen('http://127.0.0.1:8769/healthz',timeout=1).close();break
                except OSError: time.sleep(.1)
            else: raise RuntimeError('Server failed to start')
            with sync_playwright() as p:
                browser=p.chromium.launch()
                for size in [{'width':1440,'height':900},{'width':390,'height':844},{'width':844,'height':390}]:
                    page=browser.new_page(viewport=size,has_touch=size['width']==390)
                    errors=[]
                    next_calls=[]
                    completion={'finished':False,'rollover':False,'refreshed':False}
                    start_modes=[]
                    page.on('pageerror',lambda error: errors.append(str(error)))
                    def route(r):
                        path=r.request.url.split('/api')[-1]
                        if path=='/me':
                            day=EDITION
                            now=time.time()
                            finished=completion['finished']
                            if completion['rollover']:
                                midnight=datetime.fromtimestamp(reset_at(EDITION),ZONE)
                                if not completion['refreshed']:
                                    completion['refreshed']=True;now=midnight.timestamp()-1.5
                                else:
                                    day=midnight.date().isoformat();now=midnight.timestamp()+1;finished=False
                            data={'username':None,'guest':True,'stats':{'rounds':0,'points':0,'average':0},'active':[],'pool':80,'streak':0,'day':day,'server_now':now,'daily_reset_at':reset_at(day),'daily_available':True,'daily_progress':{'finished':True,'scores':[100,80,55,32,100],'grades':['Best move','Okay','Inaccuracy','Mistake','Best move']} if finished else None}
                        elif path=='/runs':
                            start_modes.append(r.request.post_data_json['mode'])
                            data=state(); data.pop('fen'); data.pop('round'); data['deadline']=None
                            if start_modes[-1]=='unlimited':data.update(mode='endless',total=None,day=None)
                            if start_modes[-1]=='refresh':data.update(mode='refresh',total=5,day=None)
                        elif path.endswith('/next'):
                            body=r.request.post_data_json; next_calls.append(body)
                            data=state(); data['round']=5
                            if start_modes[-1]=='unlimited':data.update(mode='endless',total=None,day=None,round=1)
                            if start_modes[-1]=='refresh':data.update(mode='refresh',total=5,day=None,round=1)
                            data['starts_at']=data['server_now']+(2.4 if body.get('intro') else 0); data['deadline']=data['starts_at']+25
                        elif path.endswith('/submit'):
                            data=state(True)
                            data.update(finished=True,round=5,score=367,scores=[100,80,55,32,100],grades=['Best move','Okay','Inaccuracy','Mistake','Best move'],best_count=2,completion={'community':{'count':4,'below':2,'tied':1,'scores':{'200':1,'300':1,'367':1,'500':1}},'record':{'streak':2,'played':3,'average':350,'best':400},'rounds':[{'round':i+1,'played':'e4','best':'e4','points':s,'grade':g} for i,(s,g) in enumerate(zip([100,80,55,32,100],['Best move','Okay','Inaccuracy','Mistake','Best move']))]})
                            completion['finished']=True
                        elif path.endswith('/explanation'): data={'score':100,'best':state(True)['result']['chosen']|{'steps':[]},'chosen':state(True)['result']['chosen']|{'steps':[]},'evidence':[],'summary':'Nice work! The move controls the center.','humanized':'The pawn moves to e4 and controls the middle of the board.','lesson':[{'label':'Best move','uci':'e2e4','san':'e4','through':2,'pivot':1,'steps':[{'ply':1,'uci':'e2e4','san':'e4','text':'Your pawn moves from e2 to e4.','focus':['e4','d5']},{'ply':2,'uci':'e7e5','san':'e5','text':'Their pawn moves from e7 to e5.','focus':['e5','d4','f4']}]}]}
                        else: data=state()
                        r.fulfill(json=data)
                    engine_requests=[]
                    def engine_route(r):
                        engine_requests.append(r.request.url)
                        r.fulfill(content_type='application/javascript',body="onmessage=e=>{if(e.data==='uci')postMessage('uciok');else if(e.data==='isready')postMessage('readyok');else if(e.data.startsWith('go ')){postMessage('info depth 12 score cp 275');postMessage('bestmove e2e4');}};")
                    page.route('**/static/engine/stockfish-19-lite-single.js',engine_route)
                    page.route('**/api/**',route)
                    page.goto('http://127.0.0.1:8769')
                    page.locator('#settingsBtn').click()
                    assert page.locator('#appearancePanel').is_visible()
                    page.locator('#settingsAppearance').click()
                    assert page.locator('#pieceSet').is_visible()
                    page.locator('#boardSet').select_option('blue')
                    assert page.locator('html').get_attribute('data-board-theme')=='blue'
                    # Test blue as an optional palette, then restore the actual default
                    # before the animated board demonstration and review tests.
                    page.locator('#boardSet').select_option('sage')
                    expect(page.locator('html')).to_have_attribute('data-board-theme','sage')
                    page.locator('#doneSettings').click()
                    assert not page.locator('#appearancePanel').is_visible()
                    assert page.locator('#heroBoard .square').count()==64
                    assert page.locator('#heroFloat img[data-piece]').count()==32
                    hero=page.locator('#heroBoard').bounding_box()
                    assert abs(hero['width']-hero['height'])<1, hero
                    if size['width']==390:
                        page.emulate_media(reduced_motion='reduce')
                    page.evaluate("window.stagedPieces=Array.from(document.querySelectorAll('#heroFloat .heroFloatPiece'))")
                    page.locator('#solo').click()
                    if size['width']!=390:
                        page.locator('#heroStage.heroFlight').wait_for(state='attached')
                        page.locator('#heroStage .pulledPiece').first.wait_for(state='attached')
                        assert page.locator('#heroStage .pulledPiece').count()==32
                        assert page.evaluate("Array.from(document.querySelectorAll('#heroStage .pulledPiece')).every(el=>window.stagedPieces.includes(el))")
                        assert page.locator('body').evaluate("el=>el.classList.contains('launching')")
                        page.locator('#heroStage.heroFlight').wait_for(state='detached')
                        expect(page.locator('body.launching')).to_have_count(0)
                        assert next_calls==[{'intro':True}]
                    else:
                        assert not page.locator('#heroStage.heroFlight').count()
                        page.locator('#board').wait_for(state='visible')
                        assert next_calls==[{'intro':False}]
                    assert page.locator('#clock').inner_text() in ('25s','24s')
                    pawn=page.locator('#board [data-square="e2"] img')
                    pawn.wait_for(state='visible')
                    original=pawn.bounding_box()
                    original_board=page.locator('#board').bounding_box()
                    expect(page.locator('#evalRail')).to_be_hidden()
                    assert not engine_requests
                    page.evaluate("window.originalPawn=document.querySelector('#board [data-square=e2] img')")
                    page.locator('#board [data-square="e2"]').click()
                    assert page.evaluate("window.originalPawn===document.querySelector('#board [data-square=e2] img')")
                    assert pawn.bounding_box()==original
                    assert page.locator('#board').bounding_box()==original_board
                    assert page.locator('#board .legal').count()==2
                    page.locator('#board [data-square="e2"]').click()
                    assert page.locator('#board .legal').count()==0
                    page.locator('#hintToggle').click()
                    page.locator('#board [data-square="e2"]').click()
                    assert page.locator('#board .legal').count()==0
                    page.locator('#board [data-square="e4"]').click()
                    assert page.locator('#board [data-square="e4"] img[data-piece="P"]').count()==1
                    moved=page.locator('#board [data-square="e4"] img').bounding_box()
                    assert abs(moved['width']-original['width'])<.1 and abs(moved['height']-original['height'])<.1
                    assert page.evaluate("window.originalPawn===document.querySelector('#board [data-square=e4] img')")
                    page.locator('#resetMove').click()
                    assert page.locator('#board [data-square="e2"] img[data-piece="P"]').count()==1
                    if size['width']>1000:
                        a=page.locator('#board [data-square="e2"]').bounding_box();b=page.locator('#board [data-square="e4"]').bounding_box()
                        page.mouse.move(a['x']+a['width']/2,a['y']+a['height']/2)
                        page.mouse.down();page.mouse.move(b['x']+b['width']/2,b['y']+b['height']/2,steps=8);page.mouse.up()
                    else:
                        page.locator('#board [data-square="e2"]').click();page.locator('#board [data-square="e4"]').click()
                    assert page.locator('#board [data-square="e4"] img[data-piece="P"]').count()==1
                    page.locator('#submit').click()
                    page.locator('#roundScore').wait_for()
                    assert page.locator('#roundScore').inner_text()=='Best move'
                    expect(page.locator('#evalRail')).to_be_visible()
                    expect(page.locator('#evalNumber')).to_have_text('+0.2')
                    rail=page.locator('#evalRail').bounding_box()
                    assert rail['x']+rail['width']<=original_board['x'] and abs(rail['height']-original_board['height'])<1
                    assert page.locator('#board').bounding_box()==original_board
                    page.locator('#humanizeBtn').click()
                    assert page.locator('#humanizedExplanation').is_visible()
                    expect(page.locator('#humanizedExplanation')).to_contain_text('middle of the board')
                    assert page.locator('#board').is_visible()
                    # Deliberately leave unrelated manual markings and focus before replay.
                    page.locator('#board [data-square=a3]').click(modifiers=['Shift'])
                    page.locator('#board [data-square=b5]').click(modifiers=['Shift'])
                    expect(page.locator('#board polyline[data-arrow=a3b5]')).to_have_count(1)
                    page.locator('#board [data-square=h8]').focus()
                    page.locator('#showCoachLessonBtn').click()
                    assert page.locator('#lessonTab').is_visible()
                    moving=page.locator('#board .demoMoving')
                    arrow=page.locator('#board .demoArrow polyline')
                    def check_preview(source,uci):
                        expect(moving).to_have_count(1)
                        expect(moving).to_have_attribute('data-square',source)
                        expect(moving.locator('img[data-piece]')).to_have_count(1)
                        assert moving.evaluate("e=>getComputedStyle(e).boxShadow").startswith('rgb(17, 17, 17)')
                        expect(arrow).to_have_count(1)
                        expect(arrow).to_have_attribute('data-arrow',uci)
                        expect(page.locator('#board .selected,#board .target,#board .lessonFocus')).to_have_count(0)
                        assert page.locator('#board .square').evaluate_all("els=>els.filter(e=>{const s=getComputedStyle(e);return s.boxShadow!=='none'||s.outlineStyle!=='none'||s.backgroundImage!=='none'}).map(e=>e.dataset.square)")==[source]
                        expect(page.locator('#board .moveArrows polyline')).to_have_count(1)
                    def check_clear():
                        expect(moving).to_have_count(0)
                        expect(arrow).to_have_count(0)
                        expect(page.locator('#board .demoFlight,#board .demoFlyingOrigin')).to_have_count(0)
                        expect(page.locator('#board .selected,#board .target,#board .lessonFocus')).to_have_count(0)
                        assert page.locator('#board .square').evaluate_all("els=>els.every(e=>{const s=getComputedStyle(e);return s.boxShadow==='none'&&s.outlineStyle==='none'&&s.backgroundImage==='none'})")
                        expect(page.locator('#board .moveArrows polyline')).to_have_count(0)
                    check_preview('e2','e2e4')
                    expect(page.locator('#board [data-square=e4] img[data-piece=P]')).to_have_count(1)
                    check_clear()
                    expect(page.locator('#lessonText')).to_contain_text('Your pawn moves')
                    check_preview('e7','e7e5')
                    expect(page.locator('#board [data-square=e5] img[data-piece=p]')).to_have_count(1)
                    check_clear()
                    page.locator('#lessonPrev').click()
                    page.locator('#lessonPrev').click()
                    assert page.locator('#board [data-square=e2] img[data-piece=P]').count()==1
                    check_clear()
                    page.locator('#settingsBtn').click()
                    page.locator('#darkSetting').check()
                    page.locator('#doneSettings').click()
                    page.locator('#lessonNext').click()
                    check_preview('e2','e2e4')
                    expect(page.locator('#board [data-square=e4] img[data-piece=P]')).to_have_count(1)
                    check_clear()
                    page.locator('#settingsBtn').click()
                    page.locator('#darkSetting').uncheck()
                    page.locator('#doneSettings').click()
                    page.locator('#tabSummary').click()
                    check_clear()
                    assert page.locator('#board [data-square=e4] img[data-piece=P]').count()==1
                    page.locator('#showLessonBtn').click()
                    assert page.locator('#lessonTab').is_visible()
                    page.locator('#tabMoves').click()
                    page.locator('#moveList .moveRow').nth(1).click()
                    assert page.locator('#board [data-square=d4] img[data-piece=P]').count()==1
                    expect(page.locator('#evalNumber')).to_have_text('−1.8')
                    page.locator('#nextPV').click()
                    check_preview('d7','d7d5')
                    expect(page.locator('#evalNumber')).to_have_text('+2.8')
                    check_clear()
                    expect(page.locator('#evalRail')).to_have_attribute('aria-label','Stockfish: White advantage 2.75 · Browser Stockfish · depth 12')
                    page.locator('#prevPV').click()
                    expect(page.locator('#evalNumber')).to_have_text('−1.8')
                    for button in ('showChosenLine','showBestLine'):
                        page.locator('#'+button).click()
                        assert page.locator('#'+button).get_attribute('aria-pressed')=='true'
                        check_preview('e2','e2e4')
                        page.locator('#board [data-square=e4] img[data-piece=P]').wait_for()
                        check_clear()
                        page.locator('#'+button).click()
                        assert page.locator('#'+button).get_attribute('aria-pressed')=='false'
                        page.locator('#board [data-square=d4] img[data-piece=P]').wait_for()
                    page.locator('#prevPV').click()
                    page.locator('#board [data-square=d2] img[data-piece=P]').wait_for()
                    page.locator('#showBestLine').click()
                    page.locator('#board [data-square=e4] img[data-piece=P]').wait_for()
                    page.locator('#showBestLine').click()
                    page.locator('#board [data-square=d2] img[data-piece=P]').wait_for()
                    # Annotations are geometric and need not be legal moves or occupied squares.
                    page.locator('#board [data-square=a3]').click(modifiers=['Shift'])
                    page.locator('#board [data-square=b5]').click(modifiers=['Shift'])
                    arrow=page.locator('#board polyline[data-arrow=a3b5]')
                    assert arrow.get_attribute('data-shape')=='knight'
                    pts=[tuple(map(float,x.split(','))) for x in arrow.get_attribute('points').split()]
                    assert len(pts)==3 and pts[0][0]==pts[1][0] and pts[1][1]==pts[2][1]
                    page.locator('#board [data-square=c3]').click(modifiers=['Shift'])
                    page.locator('#board [data-square=h4]').click(modifiers=['Shift'])
                    assert page.locator('#board polyline[data-arrow=c3h4]').get_attribute('data-shape')=='straight'
                    if size['width']>1000:
                        a=page.locator('#board [data-square=b3]').bounding_box();z=page.locator('#board [data-square=f6]').bounding_box()
                        page.mouse.move(a['x']+a['width']/2,a['y']+a['height']/2)
                        page.mouse.down(button='right')
                        page.mouse.move(z['x']+z['width']/2,z['y']+z['height']/2,steps=5)
                        page.mouse.up(button='right')
                        assert page.locator('#board polyline[data-arrow=b3f6]').count()==1
                    reviewed=page.locator('#board').bounding_box()
                    assert all(abs(reviewed[k]-original_board[k])<.1 for k in ('x','y','width','height')), (size,reviewed,original_board)
                    page.locator('#settingsBtn').click()
                    assert page.locator('#generalSettings').is_visible()
                    page.locator('#darkSetting').check()
                    assert page.locator('html').get_attribute('data-dark')=='on'
                    expect(page.locator('#moveList .moveRow.active')).to_have_css('background-color','rgb(54, 75, 59)')
                    page.locator('#settingsGameplay').click()
                    assert page.locator('#arrowSetting').is_visible()
                    page.locator('#doneSettings').click()
                    assert page.locator('#board').bounding_box()==reviewed
                    assert not errors, errors
                    for id in ['board','next']:
                        rect=page.locator('#'+id).bounding_box()
                        assert rect and rect['y']>=0 and rect['y']+rect['height']<=size['height']+1, (size,id,rect)
                    assert page.evaluate('document.documentElement.scrollHeight <= innerHeight + 1')
                    expect(page.locator('#next')).to_have_text('View results →')
                    page.locator('#next').click()
                    expect(page.locator('#dailyResults')).to_be_visible()
                    expect(page.locator('#completedScore')).to_have_text('367')
                    expect(page.locator('#completedBest')).to_have_text('2 / 5 best moves')
                    card=page.locator('.completionCard').bounding_box()
                    assert card and card['width']<=571, (size,card)
                    expect(page.locator('#completedTier')).to_have_text('Rook')
                    expect(page.locator('#completedTrack .rankStep')).to_have_count(6)
                    expect(page.locator('#completedTrack .earned')).to_contain_text('Rook')
                    expect(page.locator('#completedCommunity')).to_contain_text('Ahead of 50% of 4 other players')
                    expect(page.locator('#completedDistribution .distributionCol')).to_have_count(6)
                    expect(page.locator('#completedRecord')).to_contain_text('2 day streak')
                    page.locator('#completedTierGuide summary').click()
                    expect(page.locator('#completedTierList .rankGuideRow')).to_have_count(6)
                    page.locator('#completedTierGuide summary').click()
                    page.locator('#completedRecap summary').click()
                    expect(page.locator('#completedRounds .resultRound')).to_have_count(5)
                    page.locator('#completedRecap summary').click()
                    expect(page.locator('.completionActions button')).to_have_count(3)
                    if size['width']==1440:
                        page.locator('#completedOther').click()
                        expect(page.locator('#more')).to_be_visible()
                        page.locator('#homeBtn').click()
                    elif size['width']==844:
                        page.locator('#completedInfinite').click()
                        expect(page.locator('#roundLabel')).to_contain_text('UNLIMITED')
                        expect(page.locator('#game')).to_be_visible()
                        expect(page.locator('body.launching')).to_have_count(0)
                        page.locator('#homeBtn').click()
                        assert start_modes[-1]=='unlimited'
                    else:
                        page.locator('#completedMenu').click()
                    expect(page.locator('#home')).to_be_visible()
                    expect(page.locator('#solo')).to_be_disabled()
                    expect(page.locator('#solo')).to_contain_text('Locked')
                    expect(page.locator('#dailyNext')).to_contain_text('Next five boards in')
                    assert page.locator('#dailyNext').bounding_box()['y']+page.locator('#dailyNext').bounding_box()['height']<=page.locator('#solo').bounding_box()['y']
                    expect(page.locator('#solo')).to_have_css('background-color','rgb(68, 68, 68)')
                    assert not any(char.isdigit() for char in page.locator('#solo').inner_text())

                    page.locator('#dailyRefresh').click()
                    expect(page.locator('#roundLabel')).to_contain_text('FRESH FIVE · UNRANKED')
                    expect(page.locator('#game')).to_be_visible()
                    expect(page.locator('body.launching')).to_have_count(0)
                    assert start_modes[-1]=='refresh'
                    expect(page.locator('#evalRail')).to_be_hidden()
                    page.locator('#homeBtn').click()
                    expect(page.locator('#home')).to_be_visible()
                    expect(page.locator('#solo')).to_be_disabled()
                    expect(page.locator('#dailyNext')).to_contain_text('Next five boards in')
                    page.reload()
                    expect(page.locator('#solo')).to_be_disabled()
                    expect(page.locator('#solo')).to_contain_text('Locked')
                    if size['width']==1440:
                        completion['rollover']=True
                        page.locator('#homeBtn').click()
                        expect(page.locator('#solo')).to_be_enabled(timeout=20000)
                        expect(page.locator('#solo')).to_contain_text('Play today')
                    assert not errors, errors
                    print('UI passed',size)
                    page.close()
                browser.close()
        finally:
            server.terminate();server.wait(timeout=10)
if __name__=='__main__':main()
