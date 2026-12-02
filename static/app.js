'use strict';
const $=id=>document.getElementById(id);
let run=null, selected=null, destination=null, choice=null, line=null, pvIndex=0, offset=0, busy=false, profile=null;
const files='abcdefgh', names={k:'king',q:'queen',r:'rook',b:'bishop',n:'knight',p:'pawn'};
async function api(path,body){
 const opts=body===undefined?{cache:'no-store'}:{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)};
 const res=await fetch('/api'+path,opts); const data=await res.json();
 if(!res.ok) throw Error(typeof data.detail==='string'?data.detail:'Request could not be completed.'); return data;
}
function notice(text=''){ $('notice').textContent=text; }
async function act(fn){if(busy)return; busy=true;notice();try{await fn();}catch(e){notice(e.message);}finally{busy=false;}}
function page(name){if(name!=='game'){stopEval(true);endLesson(false);resetReplay();$('launchStatus').textContent='';}if(name!=='rooms')window.BestMoveRooms?.stop();document.body.classList.toggle('inGame',name==='game');document.body.classList.toggle('atHome',name==='home');if($('appearancePanel').open)$('appearancePanel').close();if(name!=='game')stopAnalysis();for(const x of ['home','game','leader','account','rooms','more','dailyResults']) $(x).hidden=x!==name;notice();}
function timed(){return $('timedPractice').checked;}
const dailyMode=m=>m==='daily'||m==='solo';
const setMode=m=>dailyMode(m)||m==='refresh';
const endlessMode=m=>m==='endless'||m==='unlimited';
function grade(s){return s>=98?'Excellent':s>=95?'Great':s>=85?'Good':s>=70?'Okay':s>=35?'Inaccuracy':'Blunder';}
function gradeClass(g){return ({'Best move':'best','Excellent':'good','Great':'good','Good':'good','Okay':'okay','Inaccuracy':'inaccuracy','Mistake':'mistake','Blunder':'blunder','Time expired':'timeout'})[g]||'okay';}
let hints=true;try{hints=localStorage.getItem('bestmove.hints')!=='off';}catch{}
function setHints(value){hints=value;$('legalHints').checked=hints;$('hintToggle').textContent=hints?'Hints on':'Hints off';$('hintToggle').setAttribute('aria-pressed',String(hints));try{localStorage.setItem('bestmove.hints',hints?'on':'off');}catch{}if(run?.fen)renderBoard();document.dispatchEvent(new Event('bestmove-settings'));}
function preview(fen,uci){const map=parse(fen);if(!uci)return map;const from=uci.slice(0,2),to=uci.slice(2,4),p=map[from];if(!p)return map;const white=p===p.toUpperCase();if(p.toLowerCase()==='p'&&from[0]!==to[0]&&!map[to])delete map[to[0]+from[1]];if(p.toLowerCase()==='k'&&Math.abs(files.indexOf(from[0])-files.indexOf(to[0]))===2){const r=from[1],ks=to[0]==='g';map[(ks?'f':'d')+r]=map[(ks?'h':'a')+r];delete map[(ks?'h':'a')+r];}delete map[from];map[to]=uci[4]?(white?uci[4].toUpperCase():uci[4]):p;return map;}
function parse(fen){const map={};fen.split(' ')[0].split('/').forEach((rank,i)=>{let col=0;for(const c of rank){if(/[1-8]/.test(c))col+=Number(c);else map[files[col++]+(8-i)]=c;}});return map;}
// Squares are mounted once per orientation. Selection changes only classes.
// Existing images are retained or transferred to the new square, never reloaded.
let boardOrientation=null, squareNodes=new Map();
function renderBoard(){
 if(!run||!run.fen)return;
 const fen=line&&pvIndex?line.pv[pvIndex-1].fen:run.fen, board=preview(fen,!run.result?choice:null), white=run.turn==='White';
 $('board').classList.toggle('reviewing',!!run.result);
 // Review squares are read-only. Keep keyboard focus on the board as a group,
 // not on an unrelated square left over from the player's move.
 $('board').tabIndex=run.result?0:-1;
 const legal=run.result?[]:run.legal;
 const targets=new Set((hints&&!choice?legal:[]).filter(m=>m.slice(0,2)===selected).map(m=>m.slice(2,4)));
 const moving=run.result&&demoMove?demoMove.slice(0,2):null;
 $('board').classList.toggle('demoActive',!!moving);
 if(boardOrientation!==white||squareNodes.size!==64){
  boardOrientation=white;squareNodes=new Map();
  const fragment=document.createDocumentFragment();
  for(let y=0;y<8;y++)for(let x=0;x<8;x++){
   const f=white?x:7-x,r=white?8-y:y+1,sq=files[f]+r;
   const el=document.createElement('button');el.type='button';el.dataset.square=sq;el.className='square '+((f+r)%2===0?'light':'dark');
   if(x===0){const label=document.createElement('span');label.className='coord rank';label.textContent=r;el.append(label);}
   if(y===7){const label=document.createElement('span');label.className='coord file';label.textContent=files[f];el.append(label);}
   el.addEventListener('click',()=>pick(sq));fragment.append(el);squareNodes.set(sq,el);
  }
  $('board').replaceChildren(fragment);
 }
 const reusable=new Map();
 for(const [sq,el] of squareNodes){
  const img=el.querySelector('img[data-piece]');
  if(img&&img.dataset.piece!==board[sq]){img.remove();const list=reusable.get(img.dataset.piece)||[];list.push(img);reusable.set(img.dataset.piece,list);}
 }
 for(const [sq,el] of squareNodes){
  const p=board[sq];
  if(p&&!el.querySelector('img[data-piece]')){const list=reusable.get(p);const img=list?.pop()||window.BestMoveAppearance.piece(p);el.append(img);}
  el.setAttribute('aria-label',sq+(p?' '+(p===p.toUpperCase()?'white ':'black ')+names[p.toLowerCase()]:' empty')+(sq===moving?', moving piece':''));
  el.tabIndex=run.result?-1:0;
  el.classList.remove('lessonFocus');
  el.classList.toggle('demoMoving',!!p&&sq===moving);
  el.classList.toggle('occupied',!!p);el.classList.toggle('selected',!run.result&&sq===selected);
  el.classList.toggle('target',!run.result&&sq===destination);el.classList.toggle('legal',targets.has(sq));
 }
 window.BestMoveClub.drawArrows($('board'),!run.result&&selected&&!choice?legal.filter(m=>m.slice(0,2)===selected):[],moving?demoMove:null);
 updateEval(fen);
}
function clear(){selected=null;destination=null;choice=null;$('promotion').hidden=true;$('submit').disabled=true;$('selection').textContent='';}
function pick(sq){
 if(!run||run.result||run.closed||busy||document.body.classList.contains('launching')||(run.starts_at&&Date.now()+offset<run.starts_at*1000))return;
 const moves=run.legal.filter(m=>m.slice(0,2)===selected&&m.slice(2,4)===sq);
 if(sq===selected&&!choice){clear();renderBoard();return;}
 if(choice&&sq===destination){clear();renderBoard();return;}
 if(moves.length){destination=sq;choice=moves.find(m=>m.length===4)||moves.find(m=>m[4]===$('promote').value)||moves[0];$('promotion').hidden=moves.length===1;$('submit').disabled=false;$('selection').textContent='Selected: '+choice;}
 else if(run.legal.some(m=>m.slice(0,2)===sq)){clear();selected=sq;$('selection').textContent='Choose a destination for '+sq;}
 else{clear();}
 renderBoard();
}
// The bar is white-centric, but follows the board's orientation.
// Stored root-move scores are mover-centric; browser UCI scores are side-to-move-centric.
let evalWorker=null,evalDelay=null,evalTimeout=null,evalKey=null,evalGeneration=0,evalCache=new Map();
function stopEval(hide=false){
 evalGeneration++;clearTimeout(evalDelay);clearTimeout(evalTimeout);
 if(evalWorker){evalWorker.terminate();evalWorker=null;}
 evalKey=null;
 if(hide){$('evalRail').hidden=true;evalCache.clear();}
}
function whiteScore(cp,mate,white){
 if(Number.isFinite(mate))return {mate:mate*(white?1:-1),mateWinner:mate===0?!white:(mate>0)===white};
 if(Number.isFinite(cp))return {cp:cp*(white?1:-1)};
 return null;
}
function displayEval(score,source){
 const rail=$('evalRail'),rect=$('evalWhite'),label=$('evalNumber');
 rail.hidden=false;
 const whiteBottom=run.turn==='White';
 let fraction=.5,text='—',description=source;
 if(score){
  if('mate' in score){
   fraction=score.mateWinner?1:0;text=(score.mateWinner?'+':'−')+'M'+Math.abs(score.mate);
   description=(score.mateWinner?'White':'Black')+' has mate'+(score.mate===0?'':' in '+Math.abs(score.mate))+' · '+source;
  }else{
   fraction=Math.max(.02,Math.min(.98,.5+.5*Math.tanh(score.cp/400)));
   text=(score.cp<0?'−':score.cp>0?'+':'')+(Math.abs(score.cp)/100).toFixed(1);
   description=(score.cp===0?'Equal evaluation':(score.cp>0?'White':'Black')+' advantage '+(Math.abs(score.cp)/100).toFixed(2))+' · '+source;
  }
 }
 rect.setAttribute('height',String(fraction*100));rect.setAttribute('y',String(whiteBottom?(1-fraction)*100:0));
 rail.classList.toggle('evalUnknown',!score);
 label.textContent=text;rail.title=description;rail.setAttribute('aria-label','Stockfish: '+description);
}
function updateEval(fen){
 if(!run?.result||$('game').hidden){if(!$('evalRail').hidden||evalKey)stopEval(true);return;}
 const key=run.id+':'+run.round+':'+fen;
 if(key===evalKey)return;
 stopEval();evalKey=key;
 const cached=evalCache.get(key);
 if(cached){displayEval(cached.score,cached.source);return;}
 const stored=pvIndex===0?run.result.moves[0]:pvIndex===1?line:null;
 if(stored){
  const score=whiteScore(stored.cp,stored.mate,run.turn==='White');
  if(score){displayEval(score,pvIndex===0?'Stored Stockfish · original position':'Stored Stockfish · move evaluation');return;}
 }
 displayEval(null,'Evaluating this position…');
 const gen=evalGeneration;
 evalDelay=setTimeout(()=>{
  if(gen!==evalGeneration||!run?.result||$('game').hidden)return;
  const unavailable=()=>{
   if(gen!==evalGeneration)return;
   if(evalWorker){evalWorker.terminate();evalWorker=null;}
   clearTimeout(evalTimeout);displayEval(null,'No evaluation available for this position (browser Stockfish unavailable or timed out).');
  };
  try{evalWorker=new Worker('/static/engine/stockfish-19-lite-single.js');}catch{unavailable();return;}
  const current=evalWorker,white=fen.split(' ')[1]==='w';
  let latest=null;
  evalTimeout=setTimeout(unavailable,12000);
  current.onerror=unavailable;
  current.onmessage=e=>{
   if(gen!==evalGeneration||evalWorker!==current)return;
   for(const raw of String(e.data).split('\n')){
    const msg=raw.trim();
    if(msg==='uciok')current.postMessage('isready');
    else if(msg==='readyok'){current.postMessage('position fen '+fen);current.postMessage('go depth 12');}
    else if(msg.startsWith('info ')&&!/\b(?:lowerbound|upperbound)\b/.test(msg)){
     const m=msg.match(/\bscore (cp|mate) (-?\d+)/),d=msg.match(/\bdepth (\d+)/);
     if(!m||!d)continue;
     const n=Number(m[2]),score=whiteScore(m[1]==='cp'?n:null,m[1]==='mate'?n:null,white);
     if(score){latest={score,source:'Browser Stockfish · depth '+d[1]};displayEval(latest.score,latest.source);}
    }else if(msg.startsWith('bestmove ')){
     clearTimeout(evalTimeout);current.terminate();evalWorker=null;
     if(latest){if(evalCache.size>=64)evalCache.delete(evalCache.keys().next().value);evalCache.set(key,latest);}
     else displayEval(null,'No evaluation returned for this position.');
    }
   }
  };
  current.postMessage('uci');
 },180);
}
function evaluation(m){return m.mate!==null?(m.mate>0?'M'+m.mate:'−M'+Math.abs(m.mate)):(m.cp>=0?'+':'')+(m.cp/100).toFixed(2);}
let reviewToggle=null, reviewBefore=null, replayTimer=null, replayFrame=null,demoMove=null;
let replayFlight=null,replayOrigin=null;
function stopReplay(){
 clearTimeout(replayTimer);replayTimer=null;demoMove=null;
 if(replayFrame){replayFrame.cancel();replayFrame=null;}
 if(replayFlight){replayFlight.remove();replayFlight=null;}
 if(replayOrigin){replayOrigin.classList.remove('demoFlyingOrigin');replayOrigin=null;}
 const board=$('board');
 board.classList.remove('demoActive');
 for(const el of board.querySelectorAll('.demoMoving'))el.classList.remove('demoMoving');
 window.BestMoveClub.drawArrows(board,[],null);
}
function updateReplayButtons(){
 for(const [id,kind] of [['showChosenLine','chosen'],['showBestLine','best']]){
  const el=$(id);el.setAttribute('aria-pressed',String(reviewToggle===kind));
  el.disabled=kind==='chosen'?!run?.result?.chosen:!run?.result?.moves?.length;
 }
}
function resetReplay(){stopReplay();reviewToggle=null;reviewBefore=null;updateReplayButtons();}
function showLine(m){resetReplay();line=m;pvIndex=m?.pv?.length?1:0;renderBoard();renderPV();renderMoves();}
// Show the source piece and direction BEFORE applying the move. All markers
// are transient: neither the arrival square nor a previous mover stays boxed.
function demonstrateStep(index,done=()=>{}){
 stopReplay();
 if(!run?.result||!line?.pv?.[index-1])return;
 const currentRun=run,currentLine=line,move=line.pv[index-1].uci;
 const board=$('board');
 // A demonstration is an exclusive visual layer, never a mix of user
 // annotations, legal-move arrows, or historical explanation focus squares.
 window.BestMoveClub.clearArrows(board);
 pvIndex=index-1;demoMove=move;renderBoard();renderPV();renderMoves();
 const valid=()=>run===currentRun&&line===currentLine&&!$('game').hidden&&demoMove===move;
 function finish(){
  if(!valid()){stopReplay();return;}
  stopReplay();pvIndex=index;renderBoard();renderPV();renderMoves();done();
 }
 replayTimer=setTimeout(()=>{
  replayTimer=null;
  if(!valid()){stopReplay();return;}
  const source=squareNodes.get(move.slice(0,2)),target=squareNodes.get(move.slice(2,4));
  const img=source?.querySelector('img[data-piece]');
  if(!img||!target||matchMedia('(prefers-reduced-motion: reduce)').matches||typeof img.animate!=='function'){
   finish();return;
  }
  // A single travelling piece, mounted above the board rather than clipped
  // inside its destination square. The original board remains until arrival.
  const from=source.getBoundingClientRect(),to=target.getBoundingClientRect(),b=board.getBoundingClientRect();
  const flight=document.createElement('div');flight.className='demoFlight';flight.setAttribute('aria-hidden','true');
  Object.assign(flight.style,{left:(from.left-b.left-board.clientLeft)+'px',top:(from.top-b.top-board.clientTop)+'px',width:from.width+'px',height:from.height+'px'});
  const clone=img.cloneNode(true);clone.removeAttribute('id');flight.append(clone);board.append(flight);
  replayFlight=flight;replayOrigin=img;img.classList.add('demoFlyingOrigin');
  replayFrame=flight.animate([{transform:'translate(0,0)'},{transform:'translate('+(to.left-from.left)+'px,'+(to.top-from.top)+'px)'}],{duration:240,easing:'ease-in-out',fill:'forwards'});
  replayFrame.finished.then(()=>{if(replayFlight===flight)finish();}).catch(()=>{});
 },700);
}
function toggleReplay(kind){
 const m=kind==='chosen'?run?.result?.chosen:run?.result?.moves?.[0];
 if(!m)return;
 if(reviewToggle===kind){
  stopReplay();const saved=reviewBefore;reviewToggle=null;reviewBefore=null;line=saved?.line||null;pvIndex=saved?.pvIndex||0;
  updateReplayButtons();renderBoard();renderPV();renderMoves();return;
 }
 if(!reviewToggle)reviewBefore={line,pvIndex};
 stopReplay();reviewToggle=kind;line=m;pvIndex=0;updateReplayButtons();
 if(m.pv?.length)demonstrateStep(1);
 else{renderBoard();renderPV();renderMoves();}
}
function renderPV(){ $('pvLabel').textContent=pvIndex?pvIndex+'/'+line.pv.length+' · '+line.pv[pvIndex-1].san:'Original position';$('prevPV').disabled=!pvIndex;$('nextPV').disabled=!line||pvIndex>=line.pv.length; }
function renderMoves(){const frag=document.createDocumentFragment();run.result.moves.forEach((m,i)=>{const el=document.createElement('button');el.className='moveRow'+(m.uci===run.result.move?' chosen':'')+(line&&line.uci===m.uci?' active':'');for(const s of [m.san,m.grade||'Unrated']){const span=document.createElement('span');span.textContent=s;el.append(span);}if(m.expected_loss!=null)el.title='Expected result lost: '+Number(m.expected_loss).toFixed(1)+' percentage points';el.addEventListener('click',()=>showLine(m));frag.append(el);});$('moveList').replaceChildren(frag);}
function update(data){
 if(typeof drag!=='undefined'&&drag){drag.ghost?.remove();drag.img.classList.remove('dragOrigin');drag=null;}
 stopEval(true);resetReplay();stopAnalysis();resetExplanation();$('analysisOutput').textContent='';$('shareStatus').textContent='';
 window.BestMoveClub.clearArrows($('board'));run=data;window.BestMoveClub.round(data);offset=data.server_now*1000-Date.now();clear();line=null;pvIndex=0;page('game');
 $('roundLabel').textContent=(dailyMode(run.mode)?'DAILY EDITION':run.mode==='refresh'?'FRESH FIVE · UNRANKED':endlessMode(run.mode)?'UNLIMITED':'SOLO PRACTICE')+(run.round?' · '+run.round+(run.total?' / '+run.total:''):'');
 $('total').textContent=run.scores.length?(run.best_count??run.grades?.filter(g=>g==='Best move').length??0)+' best · '+run.scores.length+' played':'';$('turn').textContent=run.finished?'Challenge complete':run.closed?'Edition closed':run.fen?run.turn+' to move':'Ready?';
 $('ready').hidden=!!run.fen||run.closed;$('playing').hidden=!run.fen;$('instructions').hidden=!!run.result;$('result').hidden=!run.result;$('submit').hidden=!!run.result||run.closed;$('resetMove').hidden=!!run.result;
 $('sharePanel').hidden=!(run.finished&&dailyMode(run.mode)); $('next').disabled=run.closed&&!run.finished; $('social').hidden=!run.result?.social; if(run.fen&&!run.result)renderBoard();
 if(run.result){const r=run.result,best=r.moves[0];window.BestMoveClub.feedback(r.grade||grade(r.points));$('roundScore').textContent=r.grade||(r.chosen?(r.rank===1?'Best move':grade(r.points)):'Time expired');$('roundScore').dataset.grade=gradeClass(r.grade);$('resultText').textContent=r.chosen?'You: '+r.chosen.san+' · Best: '+best.san:'Best: '+best.san;$('gradeLoss').textContent=r.expected_loss==null?'':'Expected result lost: '+Number(r.expected_loss).toFixed(1)+' percentage points';$('source').textContent=r.source.white+' vs '+r.source.black+' · '+r.source.date+' · Played: '+r.source.played+' · '+r.engine; if(r.source.url&&r.source.url.startsWith('https://lichess.org/training/')){const a=document.createElement('a');a.href=r.source.url;a.textContent=' · Source puzzle';a.target='_blank';a.rel='noopener noreferrer';$('source').append(a);}$('next').textContent=run.finished?(setMode(run.mode)?'View results →':'Play again →'):'Next position →';showLine(r.chosen||null);renderSocial(false);loadExplanation();}
 tick();
}
async function reveal(data){
 await window.BestMoveAppearance.ready();
 const scene=window.BestMoveHero, animated=scene.enabled();
 const prepared=animated?scene.prepare(document.body.classList.contains('atHome')?null:$('board')):null;
 try{
  const round=await api('/runs/'+data.id+'/next',{intro:!!prepared});
  if(!prepared||round.result||!round.fen||!round.starts_at||round.starts_at<=round.server_now){scene.cleanup();update(round);return;}
  document.body.classList.add('launching');
  $('launchStatus').textContent='Setting up the position.';
  update(round);
  const remaining=Math.max(0,round.starts_at*1000-(Date.now()+offset));
  try{await scene.play(prepared,$('board'),Math.min(remaining,2150));}catch(e){console.warn('Intro skipped:',e);}
  const until=round.starts_at*1000-(Date.now()+offset);
  if(until>0)await new Promise(resolve=>setTimeout(resolve,until));
 }finally{scene.cleanup();document.body.classList.remove('launching');$('launchStatus').textContent='Position ready.';tick();}
}
const resultTiers=[
 {name:'Pawn',piece:'P',min:0,max:149,note:'Every master starts somewhere.'},
 {name:'Knight',piece:'N',min:150,max:249,note:'Finding your way through the position.'},
 {name:'Bishop',piece:'B',min:250,max:349,note:'Seeing the board more clearly.'},
 {name:'Rook',piece:'R',min:350,max:424,note:'Solid play. You held your ground.'},
 {name:'Queen',piece:'Q',min:425,max:499,note:'An impressive command of the board.'},
 {name:'King',piece:'K',min:500,max:500,note:'Five best moves. A perfect edition.'}
];
const resultTier=score=>resultTiers.find(t=>score>=t.min&&score<=t.max)||resultTiers[0];
function resultIcon(piece){const img=window.BestMoveAppearance.piece(piece);img.classList.add('resultPiece');return img;}
let completedRun=null;
function dailyResults(data){
 if(!data?.finished||!setMode(data.mode))return;
 completedRun=data;
 const scores=data.scores||[],grades=data.grades||[],total=data.total||5,ranked=dailyMode(data.mode);
 const score=data.score??scores.reduce((a,b)=>a+b,0),tier=resultTier(score),details=data.completion||{};
 $('completedEdition').textContent=ranked?'DAILY EDITION · '+data.day+' ET':'FRESH FIVE · UNRANKED';
 $('dailyResultsTitle').textContent=ranked?'Daily complete':'Practice complete';
 $('completedScore').textContent=String(score);
 $('completedMax').textContent=' / '+(total*100);
 $('completedBest').textContent=(data.best_count??grades.filter(g=>g==='Best move').length)+' / '+total+' best moves';
 $('completedPiece').replaceChildren(resultIcon(tier.piece));$('completedTier').textContent=tier.name;
 $('completedTierNote').textContent=tier.note;
 const track=document.createDocumentFragment(),guide=document.createDocumentFragment();
 for(const t of resultTiers){
  const cell=document.createElement('div');cell.className='rankStep';cell.classList.toggle('earned',t===tier);
  if(t===tier)cell.setAttribute('aria-current','true');
  cell.title=t.name+' · '+(t.min===t.max?t.min:t.min+'–'+t.max);
  const label=document.createElement('span');label.textContent=t.name;cell.append(resultIcon(t.piece),label);track.append(cell);
  const row=document.createElement('div');row.className='rankGuideRow';row.classList.toggle('earned',t===tier);
  const name=document.createElement('strong');name.textContent=t.name;
  const range=document.createElement('span');range.textContent=t.min===t.max?String(t.min):t.min+'–'+t.max;
  const note=document.createElement('small');note.textContent=t.note;
  row.append(resultIcon(t.piece),name,range,note);guide.append(row);
 }
 $('completedTrack').replaceChildren(track);$('completedTierList').replaceChildren(guide);
 const peers=ranked?details.community:null,dist=$('completedDistribution');dist.replaceChildren();dist.hidden=!(peers?.count>0);
 $('completedCommunity').textContent=!ranked?'Practice result · not ranked':!peers?.count?'No other completed results for this edition yet.':
 'Ahead of '+Math.round(100*peers.below/peers.count)+'% of '+peers.count+' other '+(peers.count===1?'player':'players')+(peers.tied?' · '+peers.tied+' tied':'')+(peers.count<20?' · small sample':'');
 if(peers?.count){
  for(const t of resultTiers){
   const count=Object.entries(peers.scores||{}).reduce((n,[value,c])=>n+(Number(value)>=t.min&&Number(value)<=t.max?c:0),0);
   const col=document.createElement('div');col.className='distributionCol';col.classList.toggle('earned',t===tier);
   const n=document.createElement('span');n.textContent=String(count);
   const bar=document.createElement('div');bar.className='distributionBar';bar.style.height=Math.max(2,Math.round(48*count/peers.count))+'px';
   const label=document.createElement('small');label.textContent=t.name;
   col.title=t.name+': '+count+' other players';col.append(n,bar,label);dist.append(col);
  }
 }
 const rounds=details.rounds||scores.map((points,i)=>({round:i+1,points,grade:grades[i]})),recap=document.createDocumentFragment();
 for(const r of rounds){
  const item=document.createElement('div');item.className='resultRound';item.dataset.grade=gradeClass(r.grade);
  const n=document.createElement('strong');n.textContent=String(r.round);
  const desc=document.createElement('div');const label=document.createElement('strong');label.textContent=r.grade||'Reviewed';
  const sub=document.createElement('small');sub.textContent=r.best?'You: '+(r.played||'Time expired')+' · Best: '+r.best:'';
  desc.append(label,sub);const pts=document.createElement('strong');pts.textContent=r.points+' / 100';item.append(n,desc,pts);recap.append(item);
 }
 $('completedRounds').replaceChildren(recap);$('completedRecap').open=false;$('completedTierGuide').open=false;
 const record=ranked?details.record:null;$('completedRecord').hidden=!record;
 $('completedRecord').textContent=record?record.streak+' day streak · '+record.played+' played · avg '+record.average+' · best '+record.best:'';
 $('completedReset').hidden=!ranked;$('completedCopyStatus').textContent='';
 window.BestMoveClub.round(data);page('dailyResults');window.BestMoveClub.countdown();
 $('dailyResultsTitle').focus({preventScroll:true});
}
$('completedCopy').onclick=async()=>{
 if(!completedRun)return;
 const d=completedRun,score=d.score??d.scores.reduce((a,b)=>a+b,0);
 const message='best-move. '+(dailyMode(d.mode)?d.day:'Fresh five')+'\n'+resultTier(score).name+' · '+score+' / 500\n'+(d.best_count??0)+' / 5 best moves\n'+(d.grades||[]).map(g=>g==='Best move'?'★':['Excellent','Great','Good'].includes(g)?'■':g==='Okay'?'▪':'·').join(' ')+'\n'+location.origin;
 try{await navigator.clipboard.writeText(message);$('completedCopyStatus').textContent='Result copied.';$('completedCopy').textContent='Copied ✓';setTimeout(()=>{$('completedCopy').textContent='Copy result';},1500);}
 catch{$('completedCopyStatus').textContent='Clipboard unavailable.';notice(message);}
};
async function start(mode,clock=timed()){
 if(dailyMode(mode)&&$('solo').disabled&&!$('home').hidden)return;
 await window.BestMoveAppearance.ready();
 const data=await api('/runs',{mode,timed:dailyMode(mode)||clock});
 if(data.finished&&setMode(data.mode)){run=data;dailyResults(data);return;}
 if(data.fen||data.finished){update(data);return;}
 await reveal(data);
}
async function next(){await reveal(run);}
async function submit(move){update(await api('/runs/'+run.id+'/submit',{round:run.round,move}));}
function tick(){if($('game').hidden||!run||!run.fen){$('clock').textContent='';return;}if(!run.result&&(document.body.classList.contains('launching')||run.starts_at&&Date.now()+offset<run.starts_at*1000)){$('clock').textContent='Ready';return;}const remaining=run.deadline?Math.max(0,run.deadline*1000-Date.now()-offset):null;$('clock').textContent=run.result?'Review':remaining===null?'Untimed':(Math.ceil(remaining/1000))+'s';$('clock').classList.toggle('urgent',!run.result&&remaining!==null&&remaining<6000);if(!run.result&&remaining!==null&&remaining<=0){$('submit').disabled=true;if(!busy)act(async()=>update(await api('/runs/'+run.id)));}}
async function loadProfile(){profile=await api('/me');const engines=profile.engines||[];$('engineLabel').textContent=engines.length===1?engines[0].split(' | ')[0]+' · engine information':'About the chess engine';$('engineVersions').textContent=engines.length?'Position bank: '+engines.join('; '):'No engine-analyzed everyday positions available yet.';$('accountBtn').textContent=profile.username||'Account';$('pool').textContent=profile.pool+' analyzed positions in the library';$('edition').textContent=profile.day||'';$('profileTitle').textContent=profile.username||'Guest player';$('stats').textContent=profile.streak+' day streak · '+profile.stats.rounds+' positions played';$('authForm').hidden=!profile.guest;$('logout').hidden=profile.guest;const frag=document.createDocumentFragment();for(const r of profile.active){const b=document.createElement('button');b.textContent=(dailyMode(r.mode)?'Daily '+r.day:r.mode==='refresh'?'Fresh five (unranked)':endlessMode(r.mode)?'Unlimited':'Solo practice')+' · '+(r.timed?'Timed':'Untimed');b.addEventListener('click',()=>act(async()=>{await window.BestMoveAppearance.ready();update(await api('/runs/'+r.id));}));frag.append(b);}if(!profile.active.length)frag.append(document.createTextNode('No unfinished challenges.'));$('active').replaceChildren(frag);window.BestMoveClub.profile(profile);}
async function leaders(){page('leader');const data=await api('/leaderboard');$('leaderDate').textContent=data.day+' ET · top 100 · completed daily runs only';const frag=document.createDocumentFragment();for(const entry of data.entries){const tr=document.createElement('tr');for(const val of [entry.rank,entry.username,entry.score+' pts',entry.best+' best']){const td=document.createElement('td');td.textContent=val;tr.append(td);}frag.append(tr);}if(!data.entries.length){const tr=document.createElement('tr'),td=document.createElement('td');td.colSpan=4;td.textContent='No ranked players yet. Create an account and complete a daily challenge.';tr.append(td);frag.append(tr);}$('leaders').replaceChildren(frag);}
async function auth(kind){if(!$('authForm').reportValidity())return;await api('/'+kind,{username:$('username').value,password:$('password').value});$('password').value='';run=null;await loadProfile();}
async function freshFive(){
 const button=$('dailyRefresh');button.disabled=true;button.textContent='Preparing five…';
 try{await start('refresh');}
 finally{button.disabled=false;button.textContent='↻ Refresh boards';}
}
$('dailyRefresh').onclick=()=>act(freshFive);
$('dailyViewResults').onclick=()=>act(async()=>{
 const id=profile?.daily_progress?.id||completedRun?.id;
 if(!id)return;
 const data=await api('/runs/'+encodeURIComponent(id));
 if(data.finished&&dailyMode(data.mode))dailyResults(data);
});
$('completedInfinite').onclick=()=>act(()=>start('unlimited'));
$('completedMenu').onclick=()=>act(async()=>{page('home');await loadProfile();});
$('completedOther').onclick=()=>act(async()=>page('more'));
$('moreBtn').onclick=()=>act(async()=>page('more'));$('homeBtn').onclick=()=>act(async()=>{page('home');await loadProfile();});$('leaderBtn').onclick=()=>act(leaders);$('accountBtn').onclick=()=>act(async()=>{page('account');await loadProfile();});$('solo').onclick=()=>act(()=>start('solo'));$('practice').onclick=()=>act(()=>start('practice'));$('unlimited').onclick=()=>act(()=>start('unlimited'));$('untimed').onclick=()=>act(()=>start('practice',false));$('begin').onclick=()=>act(next);$('next').onclick=()=>act(()=>run.finished?(setMode(run.mode)?dailyResults(run):start(endlessMode(run.mode)?'unlimited':'practice')):next());$('submit').onclick=()=>act(()=>submit(choice));$('resetMove').onclick=()=>{clear();renderBoard();};$('promote').onchange=()=>{choice=selected+destination+$('promote').value;$('selection').textContent='Selected: '+choice;renderBoard();};$('prevPV').onclick=()=>{const pending=!!demoMove;stopReplay();if(!pending&&pvIndex)pvIndex--;renderBoard();renderPV();};$('nextPV').onclick=()=>{if(line&&pvIndex<line.pv.length)demonstrateStep(pvIndex+1);};$('authForm').onsubmit=e=>{e.preventDefault();act(()=>auth('login'));};$('register').onclick=()=>act(()=>auth('register'));$('logout').onclick=()=>act(async()=>{await api('/logout',{});run=null;await loadProfile();});setInterval(tick,250);

function renderSocial(expanded){
 const r=run.result,s=r.social;if(!s)return;
 const share=s.total?100*(s.counts[r.move]||0)/s.total:0;
 $('socialSummary').textContent=share.toFixed(1)+'% chose your move · '+s.total+' submissions'+(s.provisional?' · early sample':'');
 const sorted=[...r.moves].sort((a,b)=>(s.counts[b.uci]||0)-(s.counts[a.uci]||0)||b.points-a.points);
 const shown=expanded?sorted:sorted.filter((m,i)=>i<5||m.uci===r.move||m.uci===r.moves[0].uci);
 const fragment=document.createDocumentFragment();
 for(const m of shown){const row=document.createElement('div');row.className='socialrow'+(m.uci===r.move?' chosen':'');const count=s.counts[m.uci]||0,pct=s.total?100*count/s.total:0;
 const name=document.createElement('span');name.textContent=m.san+(m.uci===r.move?' · you':'');const meter=document.createElement('progress');meter.max=100;meter.value=pct;meter.setAttribute('aria-label',m.san+' popularity');const value=document.createElement('span');value.textContent=pct.toFixed(1)+'%';row.append(name,meter,value);fragment.append(row);}
 const other=sorted.filter(m=>!shown.includes(m)).reduce((n,m)=>n+(s.counts[m.uci]||0),0);
 if(!expanded&&other){const p=document.createElement('p');p.textContent='Other moves: '+(100*other/s.total).toFixed(1)+'%';fragment.append(p);}
 $('socialMoves').replaceChildren(fragment);$('moreSocial').hidden=shown.length===sorted.length;$('moreSocial').onclick=()=>renderSocial(true);
}
let worker=null,analysisTimer=null;
function stopAnalysis(){if(worker){worker.terminate();worker=null;}clearTimeout(analysisTimer);}
$('analyse').onclick=()=>act(async()=>{
 if(!run?.result)return;stopAnalysis();
 const url='/static/engine/stockfish-19-lite-single.js';
 const check=await fetch(url,{method:'HEAD'});if(!check.ok){$('analysisOutput').textContent='Browser engine not installed. See README for the optional WASM setup.';return;}
 $('analysisOutput').textContent='Loading Stockfish…';
 const fen=line&&pvIndex?line.pv[pvIndex-1].fen:run.fen;
 worker=new Worker(url);const current=worker;
 analysisTimer=setTimeout(()=>{if(worker===current){stopAnalysis();$('analysisOutput').textContent='Browser engine did not respond. Try again.';}},30000);
 worker.onerror=()=>{stopAnalysis();$('analysisOutput').textContent='Browser analysis unavailable on this device.';};
 worker.onmessage=e=>{if(worker!==current)return;const text=String(e.data);for(const message of text.split('\n')){
 if(message==='uciok'){current.postMessage('isready');}
 else if(message==='readyok'){current.postMessage('position fen '+fen);current.postMessage('go depth 14');}
 else if(message.startsWith('info ')&&message.includes(' pv ')){$('analysisOutput').textContent=message.replace(/^info /,'').slice(0,220);}
 else if(message.startsWith('bestmove ')){$('analysisOutput').textContent='Browser analysis · '+message;stopAnalysis();}
 }};current.postMessage('uci');
});
$('share').onclick=async()=>{
 const tiles=(run.grades||run.scores.map(grade)).map(g=>g==='Best move'?'★':['Excellent','Great','Good'].includes(g)?'🟩':g==='Okay'?'🟨':['Inaccuracy','Mistake'].includes(g)?'🟧':'🟥').join('');const message='best-move. '+run.day+'\n'+(run.grades||run.scores.map(grade)).join(' · ')+'\n'+tiles;
 try{await navigator.clipboard.writeText(message);$('shareStatus').textContent='Copied.';}catch{$('shareStatus').textContent=message;}
};
let explanationReport=null, explanationKey=0, explanationController=null, coachController=null;
let lessonState=null,lessonTimer=null;
function validLessons(){
 const moves=run?.result?.moves||[];
 return (explanationReport?.lesson||[]).filter(b=>{
  const m=moves.find(x=>x.uci===b.uci);
  return m&&Array.isArray(b.steps)&&b.steps.length&&Number.isInteger(b.through)&&b.through>=1&&b.through<=b.steps.length&&b.steps.every((s,i)=>m.pv[i]?.uci===s.uci&&s.ply===i+1);
 });
}
function pauseLesson(){clearTimeout(lessonTimer);lessonTimer=null;if(lessonState&&demoMove){stopReplay();showLessonStep(lessonState.index);}if($('lessonPlay'))$('lessonPlay').textContent='Play';}
function endLesson(restore){
 pauseLesson();const saved=lessonState?.before;lessonState=null;
 if(restore&&saved&&run?.result){line=saved.line;pvIndex=saved.pvIndex;renderBoard();renderPV();renderMoves();}
}
function showLessonStep(index,demonstrate=false){
 if(!lessonState)return;
 const b=lessonState.branch;
 index=Math.max(0,Math.min(index,b.through));
 line=run.result.moves.find(m=>m.uci===b.uci);
 if(demonstrate&&index>0){
  const state=lessonState;
  $('lessonText').textContent='Watch '+b.steps[index-1].san+': '+b.steps[index-1].text;
  demonstrateStep(index,()=>{if(lessonState===state)finishLessonStep(index);});return;
 }
 stopReplay();pvIndex=index;renderBoard();renderPV();renderMoves();finishLessonStep(index);
}
function finishLessonStep(index){
 if(!lessonState)return;
 const b=lessonState.branch;
 lessonState.index=index;
 const step=index?b.steps[index-1]:null;
 $('lessonPosition').textContent=index?b.label+' · '+index+' / '+b.through+' · '+step.san:b.label+' · Original position';
 $('lessonText').textContent=step?step.text:'Start from the original board. Follow '+b.san+' to see the engine’s predicted reply.';
 $('lessonPrev').disabled=index===0;$('lessonNext').disabled=index===b.through;
 const list=document.createDocumentFragment();
 b.steps.slice(0,b.through).forEach((s,i)=>{
  const el=document.createElement('button');el.type='button';el.textContent=s.san;el.setAttribute('aria-pressed',String(i+1===index));el.title=s.text;
  el.onclick=()=>{pauseLesson();showLessonStep(i+1,true);};list.append(el);
 });
 $('lessonSequence').replaceChildren(list);
}
function playLesson(){
 if(!lessonState)return;pauseLesson();
 if(lessonState.index>=lessonState.branch.through)showLessonStep(0);
 $('lessonPlay').textContent='Pause';
 const state=lessonState;
 function advance(){
  if(lessonState!==state||$('lessonTab').hidden||$('game').hidden){pauseLesson();return;}
  const next=state.index+1;
  showLessonStep(next,true);
  if(next<state.branch.through)lessonTimer=setTimeout(advance,1800);
  else{lessonTimer=setTimeout(()=>{lessonTimer=null;$('lessonPlay').textContent='Play';},1250);}
 }
 lessonTimer=setTimeout(advance,700);
}
function chooseLesson(b,autoplay=true){
 pauseLesson();if(!lessonState)return;lessonState.branch=b;
 for(const el of $('lessonBranches').children)el.setAttribute('aria-pressed',String(el.dataset.uci===b.uci));
 showLessonStep(0);if(autoplay)playLesson();
}
function openLesson(){
 const branches=validLessons();if(!branches.length)return;
 if(!lessonState){const before={line,pvIndex};resetReplay();lessonState={before,branch:branches[0],index:0};}
 const frag=document.createDocumentFragment();
 for(const b of branches){
  const el=document.createElement('button');el.type='button';el.dataset.uci=b.uci;el.textContent=b.label+' · '+b.san;
  el.onclick=()=>chooseLesson(b);frag.append(el);
 }
 $('lessonBranches').replaceChildren(frag);
 tab('Show');chooseLesson(lessonState.branch);
}
$('lessonPrev').onclick=()=>{pauseLesson();if(lessonState)showLessonStep(lessonState.index-1);};
$('lessonNext').onclick=()=>{pauseLesson();if(lessonState)showLessonStep(lessonState.index+1,true);};
$('lessonPlay').onclick=()=>lessonTimer?pauseLesson():playLesson();
$('showLessonBtn').onclick=$('showCoachLessonBtn').onclick=$('tabShow').onclick=openLesson;
function tab(name){
 if(name!=='Show')endLesson(true);
 for(const [key,id] of [['Summary','summaryTab'],['Moves','movesTab'],['Coach','coachTab'],['Show','lessonTab']]){const selected=key===name;$('tab'+key).setAttribute('aria-pressed',String(selected));$(id).hidden=!selected;}
 $('reviewScroll').scrollTop=0;
}
function resetExplanation(){
 endLesson(false);$('showLessonBtn').disabled=true;$('showCoachLessonBtn').disabled=true;$('tabShow').disabled=true;
 explanationKey++;
 if(explanationController)explanationController.abort();
 if(coachController)coachController.abort();
 explanationReport=null;
 $('shortExplanation').textContent='';$('humanizedExplanation').textContent='';$('explainEvidence').replaceChildren();$('coachAnswer').textContent='';$('coachMethod').textContent='';$('coachQuestion').value='';$('coachAsk').disabled=false;tab('Summary');
}
function explanationPath(){return '/api/runs/'+encodeURIComponent(run.id)+'/rounds/'+run.round;}
function concise(data){return data.summary||'Replay the two engine lines to compare the moves.';}
async function loadExplanation(){
 if(!run?.result)return;
 if(explanationReport)return;
 const key=explanationKey,path=explanationPath();
 $('shortExplanation').textContent='Checking the engine line…';
 explanationController=new AbortController();
 try{
  const response=await fetch(path+'/explanation',{signal:explanationController.signal});
  const data=await response.json();if(!response.ok)throw Error(data.detail||'Explanation unavailable.');
  if(key!==explanationKey)return;
  explanationReport=data;
  const available=validLessons().length>0;for(const id of ['showLessonBtn','showCoachLessonBtn','tabShow'])$(id).disabled=!available;
  $('shortExplanation').textContent=concise(data);
  $('humanizedExplanation').textContent=data.humanized||data.summary||'';
  const fragment=document.createDocumentFragment();
  for(const fact of data.evidence){const p=document.createElement('p');p.textContent=fact.text;fragment.append(p);}
  $('explainEvidence').replaceChildren(fragment);
  updateReplayButtons();
 }catch(e){if(key===explanationKey&&e.name!=='AbortError')$('shortExplanation').textContent='Explanation unavailable. You can still replay the engine lines.';}
}
async function askCoach(question){
 if(!run?.result)return;
 if(!explanationReport)await loadExplanation();
 if(!explanationReport)return;
 const key=explanationKey,path=explanationPath();
 if(coachController)coachController.abort();
 const controller=new AbortController();coachController=controller;
 $('coachAsk').disabled=true;$('coachAnswer').textContent='Thinking…';$('coachMethod').textContent='';
 try{
  const res=await fetch(path+'/coach',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({question}),signal:controller.signal});
  const data=await res.json();if(!res.ok)throw Error(data.detail||'Coach unavailable.');
  if(key!==explanationKey||coachController!==controller)return;
  $('coachAnswer').textContent=data.text;$('coachMethod').textContent=data.method;
 }catch(e){if(key===explanationKey&&coachController===controller&&e.name!=='AbortError')$('coachAnswer').textContent=e.message;}
 finally{if(key===explanationKey&&coachController===controller)$('coachAsk').disabled=false;}
}
$('tabSummary').onclick=()=>tab('Summary');$('tabMoves').onclick=()=>tab('Moves');$('tabCoach').onclick=()=>tab('Coach');
$('humanizeBtn').onclick=()=>{tab('Coach');if(!explanationReport)loadExplanation();};
$('showChosenLine').onclick=()=>toggleReplay('chosen');
$('showBestLine').onclick=()=>toggleReplay('best');
$('coachForm').onsubmit=e=>{e.preventDefault();const question=$('coachQuestion').value.trim();if(question)askCoach(question);};
$('legalHints').onchange=()=>setHints($('legalHints').checked);$('hintToggle').onclick=()=>setHints(!hints);
$('boardSettings').onclick=()=>window.BestMoveClub.openSettings('appearance');
setHints(hints);
let drag=null,ignoreClickUntil=0;
const boardEl=$('board');
boardEl.addEventListener('click',e=>{if(Date.now()<ignoreClickUntil&&e.detail!==0){e.stopImmediatePropagation();e.preventDefault();}},true);
boardEl.addEventListener('pointerdown',e=>{
 ignoreClickUntil=0;
 if(e.button!==0||e.shiftKey||!run?.fen||run.result||run.closed||busy||document.body.classList.contains('launching')||(run.starts_at&&Date.now()+offset<run.starts_at*1000))return;
 const el=e.target.closest('[data-square]'),from=el?.dataset.square;
 if(!from||!run.legal.some(m=>m.slice(0,2)===from))return;
 const img=el.querySelector('img');if(!img)return;
 drag={id:e.pointerId,from,x:e.clientX,y:e.clientY,img,ghost:null};
});
boardEl.addEventListener('pointermove',e=>{
 if(!drag||drag.id!==e.pointerId)return;
 if(run?.result||run?.closed){endDrag(e,true);return;}
 if(!drag.ghost&&Math.hypot(e.clientX-drag.x,e.clientY-drag.y)>6){
  boardEl.setPointerCapture(e.pointerId);
  const g=drag.img.cloneNode();g.className='dragGhost';const base=drag.img.parentElement.getBoundingClientRect();g.style.width=base.width+'px';g.style.height=base.height+'px';document.body.append(g);drag.ghost=g;drag.img.classList.add('dragOrigin');
 }
 if(drag.ghost){drag.ghost.style.left=e.clientX+'px';drag.ghost.style.top=e.clientY+'px';}
});
function endDrag(e,cancel=false){
 if(!drag||drag.id!==e.pointerId)return;
 const d=drag;drag=null;
 if(boardEl.hasPointerCapture(e.pointerId))boardEl.releasePointerCapture(e.pointerId);
 if(d.ghost){d.ghost.remove();d.img.classList.remove('dragOrigin');ignoreClickUntil=Date.now()+350;
  if(!cancel&&!run?.result){const target=document.elementFromPoint(e.clientX,e.clientY)?.closest('[data-square]')?.dataset.square;if(target){clear();selected=d.from;pick(target);}}
 }
}
boardEl.addEventListener('pointerup',e=>endDrag(e));boardEl.addEventListener('pointercancel',e=>endDrag(e,true));
window.addEventListener('pointerup',e=>{if(drag)endDrag(e,true);});
boardEl.addEventListener('lostpointercapture',e=>endDrag(e,true));
document.addEventListener('bestmove-settings',()=>{if(run?.fen&&!$('game').hidden)renderBoard();});
window.BestMoveRefresh=()=>act(loadProfile);
act(async()=>{await loadProfile();if(location.hash==='#refresh'){history.replaceState(null,'',location.pathname+location.search);await freshFive();}});
window.addEventListener('hashchange',()=>{if(location.hash==='#refresh'){history.replaceState(null,'',location.pathname+location.search);act(freshFive);}});
