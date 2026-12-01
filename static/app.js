'use strict';
const $=id=>document.getElementById(id);
let run=null, selected=null, destination=null, choice=null, line=null, pvIndex=0, offset=0, busy=false, profile=null;
const files='abcdefgh', names={k:'king',q:'queen',r:'rook',b:'bishop',n:'knight',p:'pawn'};
async function api(path,body){
 const opts=body===undefined?{}:{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)};
 const res=await fetch('/api'+path,opts); const data=await res.json();
 if(!res.ok) throw Error(typeof data.detail==='string'?data.detail:'Request could not be completed.'); return data;
}
function notice(text=''){ $('notice').textContent=text; }
async function act(fn){if(busy)return; busy=true;notice();try{await fn();}catch(e){notice(e.message);}finally{busy=false;}}
function page(name){if(name!=='game')stopAnalysis();for(const x of ['home','game','leader','account']) $(x).hidden=x!==name;notice();}
function timed(){return $('timedPractice').checked;}
function parse(fen){const map={};fen.split(' ')[0].split('/').forEach((rank,i)=>{let col=0;for(const c of rank){if(/[1-8]/.test(c))col+=Number(c);else map[files[col++]+(8-i)]=c;}});return map;}
function renderBoard(){
 if(!run||!run.fen)return;
 const fen=line&&pvIndex?line.pv[pvIndex-1].fen:run.fen, board=parse(fen), white=run.turn==='White';
 const legal=run.result?[]:run.legal;const targets=legal.filter(m=>m.slice(0,2)===selected).map(m=>m.slice(2,4));
 const highlight=line&&pvIndex?line.pv[pvIndex-1].uci:null;
 const focus=document.activeElement&&document.activeElement.dataset.square;
 const fragment=document.createDocumentFragment();
 for(let y=0;y<8;y++)for(let x=0;x<8;x++){
  const f=white?x:7-x,r=white?8-y:y+1,sq=files[f]+r,p=board[sq];
  const el=document.createElement('button');el.type='button';el.dataset.square=sq;el.className='square '+((f+r)%2===0?'light':'dark');
  el.setAttribute('aria-label',sq+(p?' '+(p===p.toUpperCase()?'white ':'black ')+names[p.toLowerCase()]:' empty'));
  if(p){el.append(window.BestMoveAppearance.piece(p));el.classList.add('occupied');}
  if(sq===selected||highlight&&highlight.slice(0,2)===sq)el.classList.add('selected');
  if(sq===destination||highlight&&highlight.slice(2,4)===sq)el.classList.add('target');
  if(targets.includes(sq))el.classList.add('legal');
  if(x===0){const label=document.createElement('span');label.className='coord rank';label.textContent=r;el.append(label);}
  if(y===7){const label=document.createElement('span');label.className='coord file';label.textContent=files[f];el.append(label);}
  el.addEventListener('click',()=>pick(sq));fragment.append(el);
 }
 $('board').replaceChildren(fragment);if(focus){const el=$('board').querySelector('[data-square="'+focus+'"]');if(el)el.focus({preventScroll:true});}
}
function clear(){selected=null;destination=null;choice=null;$('promotion').hidden=true;$('submit').disabled=true;$('selection').textContent='';}
function pick(sq){
 if(!run||run.result||run.closed||busy)return;
 const moves=run.legal.filter(m=>m.slice(0,2)===selected&&m.slice(2,4)===sq);
 if(moves.length){destination=sq;choice=moves.find(m=>m.length===4)||moves.find(m=>m[4]===$('promote').value)||moves[0];$('promotion').hidden=moves.length===1;$('submit').disabled=false;$('selection').textContent='Selected: '+choice;}
 else if(run.legal.some(m=>m.slice(0,2)===sq)){clear();selected=sq;$('selection').textContent='Choose a destination for '+sq;}
 else{clear();}
 renderBoard();
}
function evaluation(m){return m.mate!==null?(m.mate>0?'M'+m.mate:'−M'+Math.abs(m.mate)):(m.cp>=0?'+':'')+(m.cp/100).toFixed(2);}
function showLine(m){line=m;pvIndex=0;renderBoard();renderPV();renderMoves();}
function renderPV(){ $('pvLabel').textContent=pvIndex?pvIndex+'/'+line.pv.length+' · '+line.pv[pvIndex-1].san:'Original position';$('prevPV').disabled=!pvIndex;$('nextPV').disabled=!line||pvIndex>=line.pv.length; }
function renderMoves(){const frag=document.createDocumentFragment();run.result.moves.forEach((m,i)=>{const el=document.createElement('button');el.className='moveRow'+(m.uci===run.result.move?' chosen':'')+(line&&line.uci===m.uci?' active':'');for(const s of [String(i+1),m.san,evaluation(m),m.points+'/100']){const span=document.createElement('span');span.textContent=s;el.append(span);}el.addEventListener('click',()=>showLine(m));frag.append(el);});$('moveList').replaceChildren(frag);}
function update(data){
 stopAnalysis();resetExplanation();$('analysisOutput').textContent='';$('shareStatus').textContent='';
 run=data;offset=data.server_now*1000-Date.now();clear();line=null;pvIndex=0;page('game');
 $('roundLabel').textContent=(run.mode==='solo'?'DAILY EDITION':run.mode==='practice'?'SOLO PRACTICE':'UNLIMITED')+(run.round?' · '+run.round+(run.total?' / '+run.total:''):'');
 $('total').textContent=run.score+(run.total?' / '+run.total*100:' pts');$('turn').textContent=run.finished?'Challenge complete':run.closed?'Edition closed':run.fen?run.turn+' to move':'Ready?';
 $('ready').hidden=!!run.fen||run.closed;$('playing').hidden=!run.fen;$('instructions').hidden=!!run.result;$('result').hidden=!run.result;$('submit').hidden=!!run.result||run.closed;$('resetMove').hidden=!!run.result;
 $('sharePanel').hidden=!(run.finished&&run.mode==='solo'); $('next').disabled=run.closed&&!run.finished; $('social').hidden=!run.result?.social; if(run.fen)renderBoard();
 if(run.result){const r=run.result,best=r.moves[0];$('roundScore').textContent=r.points+' / 100';$('resultText').textContent=(r.chosen?r.chosen.san+' · rank '+r.rank+'/'+r.moves.length+' · '+evaluation(r.chosen):'Time expired')+' · Best: '+best.san+' ('+evaluation(best)+')';$('source').textContent=r.source.white+' vs '+r.source.black+' · '+r.source.date+' · Played: '+r.source.played+' · '+r.engine; if(r.source.url&&r.source.url.startsWith('https://lichess.org/training/')){const a=document.createElement('a');a.href=r.source.url;a.textContent=' · Source puzzle';a.target='_blank';a.rel='noopener noreferrer';$('source').append(a);}$('next').textContent=run.finished?(run.mode==='solo'?'View rankings →':'Play again →'):'Next position →';showLine(best);renderSocial(false);}
 tick();
}
async function start(mode){update(await api('/runs',{mode,timed:mode==='solo'?false:timed()}));}
async function next(){update(await api('/runs/'+run.id+'/next',{}));}
async function submit(move){update(await api('/runs/'+run.id+'/submit',{round:run.round,move}));}
function tick(){if($('game').hidden||!run||!run.fen){$('clock').textContent='';return;}const remaining=run.deadline?Math.max(0,run.deadline*1000-Date.now()-offset):null;$('clock').textContent=run.result?'Reviewed':remaining===null?'Untimed':(Math.ceil(remaining/1000))+'s';$('clock').classList.toggle('urgent',!run.result&&remaining!==null&&remaining<6000);if(!run.result&&remaining!==null&&remaining<=0){$('submit').disabled=true;if(!busy)act(async()=>update(await api('/runs/'+run.id)));}}
async function loadProfile(){profile=await api('/me');$('accountBtn').textContent=profile.username||'Account';$('pool').textContent=profile.pool+' analyzed positions in the library';$('edition').textContent=profile.day+' / UTC EDITION · '+profile.streak+' DAY STREAK';$('profileTitle').textContent=profile.username||'Guest player';$('stats').textContent=profile.streak+' day streak · '+profile.stats.rounds+' rounds · '+profile.stats.points+' points · '+Number(profile.stats.average).toFixed(1)+' average';$('authForm').hidden=!profile.guest;$('logout').hidden=profile.guest;const frag=document.createDocumentFragment();for(const r of profile.active){const b=document.createElement('button');b.textContent=(r.mode==='solo'?'Daily '+r.day:r.mode==='practice'?'Solo practice':'Unlimited')+' · '+(r.timed?'Timed':'Untimed');b.addEventListener('click',()=>act(async()=>update(await api('/runs/'+r.id))));frag.append(b);}if(!profile.active.length)frag.append(document.createTextNode('No unfinished challenges.'));$('active').replaceChildren(frag);}
async function leaders(){page('leader');const data=await api('/leaderboard');$('leaderDate').textContent=data.day+' UTC · top 100 · completed daily runs only';const frag=document.createDocumentFragment();for(const entry of data.entries){const tr=document.createElement('tr');for(const val of [entry.rank,entry.username,entry.score,entry.best+'/5']){const td=document.createElement('td');td.textContent=val;tr.append(td);}frag.append(tr);}if(!data.entries.length){const tr=document.createElement('tr'),td=document.createElement('td');td.colSpan=4;td.textContent='No ranked players yet. Create an account and complete a daily challenge.';tr.append(td);frag.append(tr);}$('leaders').replaceChildren(frag);}
async function auth(kind){if(!$('authForm').reportValidity())return;await api('/'+kind,{username:$('username').value,password:$('password').value});$('password').value='';run=null;await loadProfile();}
$('homeBtn').onclick=()=>act(async()=>{page('home');await loadProfile();});$('leaderBtn').onclick=()=>act(leaders);$('accountBtn').onclick=()=>act(async()=>{page('account');await loadProfile();});$('solo').onclick=()=>act(()=>start('solo'));$('practice').onclick=()=>act(()=>start('practice'));$('unlimited').onclick=()=>act(()=>start('unlimited'));$('begin').onclick=()=>act(next);$('next').onclick=()=>act(()=>run.finished?(run.mode==='solo'?leaders():start('practice')):next());$('submit').onclick=()=>act(()=>submit(choice));$('resetMove').onclick=()=>{clear();renderBoard();};$('promote').onchange=()=>{choice=selected+destination+$('promote').value;$('selection').textContent='Selected: '+choice;};$('prevPV').onclick=()=>{if(pvIndex){pvIndex--;renderBoard();renderPV();}};$('nextPV').onclick=()=>{if(line&&pvIndex<line.pv.length){pvIndex++;renderBoard();renderPV();}};$('authForm').onsubmit=e=>{e.preventDefault();act(()=>auth('login'));};$('register').onclick=()=>act(()=>auth('register'));$('logout').onclick=()=>act(async()=>{await api('/logout',{});run=null;await loadProfile();});setInterval(tick,250);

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
 const tiles=run.scores.map(s=>s===100?'🟩':s>=75?'🟨':s>=45?'🟧':'🟥').join('');const message='best-move. '+run.day+'\n'+run.score+'/500 · '+run.scores.filter(s=>s===100).length+' perfect\n'+tiles;
 try{await navigator.clipboard.writeText(message);$('shareStatus').textContent='Copied.';}catch{$('shareStatus').textContent=message;}
};
let explanationReport=null, explanationKey=0, explanationController=null, coachController=null;
function resetExplanation(){
 explanationKey++;
 if(explanationController)explanationController.abort();
 if(coachController)coachController.abort();
 explanationReport=null;
 $('explainBody').hidden=true;
 $('explainButton').disabled=false;
 $('explainButton').textContent='Explain this move';
 $('explainStatus').textContent='';
 $('explainEvidence').replaceChildren();
 $('coachAnswer').textContent='';
 $('coachMethod').textContent='';
 $('coachQuestion').value='';
 $('coachAsk').disabled=false;
}
function explanationPath(){return '/api/runs/'+encodeURIComponent(run.id)+'/rounds/'+run.round;}
async function loadExplanation(){
 if(!run?.result)return;
 const key=explanationKey,path=explanationPath();
 $('explainBody').hidden=false;
 if(explanationReport){$('explainButton').textContent='Explanation shown';return;}
 $('explainButton').disabled=true;
 $('explainStatus').textContent='Reading the stored engine lines…';
 explanationController=new AbortController();
 try{
  const response=await fetch(path+'/explanation',{signal:explanationController.signal});
  const data=await response.json();if(!response.ok)throw Error(data.detail||'Explanation unavailable.');
  if(key!==explanationKey)return;
  explanationReport=data;
  const fragment=document.createDocumentFragment();
  for(const fact of data.evidence){const item=document.createElement('div');item.className='explainFact';const title=document.createElement('strong');title.textContent=fact.category;const p=document.createElement('p');p.textContent=fact.text;item.append(title,p);fragment.append(item);}
  $('explainEvidence').replaceChildren(fragment);
  $('showChosenLine').disabled=!data.chosen;
  $('explainStatus').textContent='';$('explainButton').textContent='Explanation shown';
  await askCoach('Why was the engine move better?');
 }catch(e){if(key===explanationKey&&e.name!=='AbortError')$('explainStatus').textContent=e.message;}
 finally{if(key===explanationKey)$('explainButton').disabled=false;}
}
async function askCoach(question){
 if(!run?.result||!explanationReport)return;
 const key=explanationKey,path=explanationPath();
 if(coachController)coachController.abort();
 const controller=new AbortController();coachController=controller;
 $('coachAsk').disabled=true;$('coachAnswer').textContent='Preparing an explanation…';$('coachMethod').textContent='';
 try{
  const res=await fetch(path+'/coach',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({question}),signal:controller.signal});
  const data=await res.json();if(!res.ok)throw Error(data.detail||'Coach unavailable.');
  if(key!==explanationKey||coachController!==controller)return;
  $('coachAnswer').textContent=data.text;$('coachMethod').textContent='Explanation method: '+data.method;
 }catch(e){if(key===explanationKey&&coachController===controller&&e.name!=='AbortError')$('coachAnswer').textContent=e.message;}
 finally{if(key===explanationKey&&coachController===controller)$('coachAsk').disabled=false;}
}
$('explainButton').onclick=loadExplanation;
$('showChosenLine').onclick=()=>{if(run?.result?.chosen)showLine(run.result.chosen);};
$('showBestLine').onclick=()=>{if(run?.result?.moves?.length)showLine(run.result.moves[0]);};
$('coachForm').onsubmit=e=>{e.preventDefault();const question=$('coachQuestion').value.trim();if(question)askCoach(question);};
for(const button of document.querySelectorAll('[data-coach]'))button.onclick=()=>{$('coachQuestion').value=button.dataset.coach;askCoach(button.dataset.coach);};
act(loadProfile);
