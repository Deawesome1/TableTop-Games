'use strict';
window.BestMoveClub=(()=>{
 const $=id=>document.getElementById(id);
 const panel=$('appearancePanel');
 const pref=(key,otherwise)=>{try{const v=localStorage.getItem(key);return v===null?otherwise:v==='on';}catch{return otherwise;}};
 function save(key,value){try{localStorage.setItem(key,value?'on':'off');}catch{}}
 const sound=$('soundSetting'),motion=$('motionSetting'),clock=$('timedPractice'),music=$('musicSetting'),dark=$('darkSetting'),arrows=$('arrowSetting'),volume=$('musicVolume'),manual=$('manualArrows');
 music.checked=pref('bestmove.music',false);dark.checked=pref('bestmove.dark',false);arrows.checked=pref('bestmove.arrows',false);
 try{volume.value=localStorage.getItem('bestmove.musicVolume')??'25';}catch{}
 function theme(){document.documentElement.dataset.dark=dark.checked?'on':'off';}
 theme();dark.onchange=()=>{save('bestmove.dark',dark.checked);theme();};
 function changed(){document.dispatchEvent(new Event('bestmove-settings'));}
 arrows.onchange=()=>{save('bestmove.arrows',arrows.checked);changed();};manual.checked=pref('bestmove.manualArrows',true);manual.onchange=()=>{save('bestmove.manualArrows',manual.checked);for(const b of document.querySelectorAll('#board,#roomBoard'))if(!manual.checked)clearArrows(b);changed();};
 sound.checked=pref('bestmove.sound',false);motion.checked=pref('bestmove.ambient',!matchMedia('(prefers-reduced-motion: reduce)').matches);clock.checked=pref('bestmove.timedPractice',true);
 function ambient(){document.documentElement.dataset.ambient=motion.checked?'on':'off';}
 ambient();motion.onchange=()=>{save('bestmove.ambient',motion.checked);ambient();};
 clock.onchange=()=>save('bestmove.timedPractice',clock.checked);
 let audio=null;
 function unlock(){if(!sound.checked&&!music.checked)return;try{const AC=window.AudioContext||window.webkitAudioContext;if(AC){audio ||= new AC();if(audio.state==='suspended')audio.resume().catch(()=>{});}}catch{}}
 sound.onchange=()=>{save('bestmove.sound',sound.checked);unlock();};
 // Original quiet generative ambient arpeggio, no recordings or external assets.
 let musicBus=null,musicTimer=null,note=0;
 function stopMusic(){clearInterval(musicTimer);musicTimer=null;if(musicBus&&audio){musicBus.gain.setTargetAtTime(0,audio.currentTime,.08);musicBus=null;}}
 function startMusic(){if(!music.checked||!audio||audio.state!=='running'||musicTimer||document.hidden)return;
  musicBus=audio.createGain();musicBus.gain.value=Number(volume.value)/100*.055;musicBus.connect(audio.destination);
  const sequence=[130.81,164.81,196,261.63,146.83,174.61,220,293.66,110,130.81,164.81,220,98,146.83,196,246.94];
  function playNote(){if(!musicBus||!music.checked)return;const t=audio.currentTime,o=audio.createOscillator(),g=audio.createGain();o.type='sine';o.frequency.value=sequence[note++%sequence.length];g.gain.setValueAtTime(.001,t);g.gain.exponentialRampToValueAtTime(.5,t+.25);g.gain.exponentialRampToValueAtTime(.001,t+2.4);o.connect(g);g.connect(musicBus);o.start(t);o.stop(t+2.5);}
  playNote();musicTimer=setInterval(playNote,1700);
 }
 music.onchange=()=>{save('bestmove.music',music.checked);if(!music.checked)stopMusic();else{unlock();if(audio)audio.resume().then(startMusic).catch(()=>{});}};
 volume.oninput=()=>{try{localStorage.setItem('bestmove.musicVolume',volume.value);}catch{}if(musicBus&&audio)musicBus.gain.setTargetAtTime(Number(volume.value)/100*.055,audio.currentTime,.1);};
 document.addEventListener('pointerdown',()=>{if(music.checked&&audio)audio.resume().then(startMusic).catch(()=>{});});
 document.addEventListener('visibilitychange',()=>{if(document.hidden)stopMusic();else startMusic();});
 document.addEventListener('pointerdown',unlock,{passive:true});
 function feedback(grade){if(!sound.checked||!audio||audio.state!=='running')return;try{const t=audio.currentTime;const tones=grade==='Best move'?[440,660]:[grade==='Blunder'?220:350];tones.forEach((hz,i)=>{const o=audio.createOscillator(),g=audio.createGain();o.type='sine';o.frequency.value=hz;const at=t+i*.09;g.gain.setValueAtTime(.001,at);g.gain.exponentialRampToValueAtTime(.055,at+.012);g.gain.exponentialRampToValueAtTime(.001,at+.12);o.connect(g);g.connect(audio.destination);o.start(at);o.stop(at+.13);});}catch{}}
 function section(name){for(const [n,id,button] of [['general','generalSettings','settingsGeneral'],['gameplay','gameplaySettings','settingsGameplay'],['appearance','appearanceSettings','settingsAppearance']]){$(id).hidden=n!==name;$(button).setAttribute('aria-pressed',String(n===name));}}
 function openSettings(name='general'){section(name);if(!panel.open)panel.showModal();}
 $('settingsBtn').onclick=()=>openSettings();$('closeSettings').onclick=$('doneSettings').onclick=()=>panel.close();$('settingsGeneral').onclick=()=>section('general');$('settingsAppearance').onclick=()=>section('appearance');$('settingsGameplay').onclick=()=>section('gameplay');
 panel.addEventListener('click',e=>{if(e.target===panel){const r=panel.getBoundingClientRect();if(e.clientX<r.left||e.clientX>r.right||e.clientY<r.top||e.clientY>r.bottom)panel.close();}});
 let day=null,resetAt=0,serverAt=0,monotonicAt=0,refreshAt=0,available=true,complete=false;
 function serverNow(){return serverAt+performance.now()-monotonicAt;}
 function syncClock(p){
  if(day!==p.day)refreshAt=0;
  day=p.day;resetAt=Number(p.daily_reset_at)*1000;serverAt=Number.isFinite(p.server_now)?p.server_now*1000:Date.now();monotonicAt=performance.now();
 }
 function countdown(){
  if(!day)return;
  if(!Number.isFinite(resetAt)||resetAt<=0){$('solo').disabled=true;$('dailyNext').textContent='Checking daily schedule…';return;}
  const seconds=Math.max(0,Math.ceil((resetAt-serverNow())/1000));
  const h=Math.floor(seconds/3600),m=Math.floor(seconds%3600/60),s=seconds%60;
  const remaining=[h,m,s].map(n=>String(n).padStart(2,'0')).join(':');
  const button=$('solo');
  const message='Next five boards in '+remaining;
  $('completedReset').textContent=message;
  if(seconds===0){
   $('completedReset').textContent='Checking next daily edition…';
   button.disabled=true;button.textContent='Checking next edition…';$('dailyNext').textContent='Checking next daily edition…';
   // Refresh the server's edition rather than granting another attempt based on a browser clock.
   if((!$('home').hidden||!$('dailyResults').hidden)&&performance.now()>=refreshAt&&window.BestMoveRefresh){
    refreshAt=performance.now()+15000;window.BestMoveRefresh();
   }
   return;
  }
  if(complete){
   button.disabled=true;button.textContent='Daily complete · Locked';
   $('dailyNext').textContent=message;
  }else if(!available){
   button.disabled=true;button.textContent='Daily unavailable';
   $('dailyNext').textContent='Waiting for new positions. '+message;
  }else{
   button.disabled=false;$('dailyNext').textContent=message;
  }

 }
 function grade(s){return s>=85?'good':s>=70?'okay':s>=35?'inaccuracy':'blunder';}
 function progress(data){
  complete=Boolean(data?.finished);
  $('dailyViewResults').hidden=!complete||!data?.id;
  const scores=data?.scores||[],bar=$('dailyProgress');bar.replaceChildren();
  for(let i=0;i<5;i++){const span=document.createElement('span');if(i<scores.length)span.dataset.grade=({'Best move':'best','Excellent':'good','Great':'good','Good':'good','Okay':'okay','Inaccuracy':'inaccuracy','Mistake':'mistake','Blunder':'blunder','Time expired':'blunder'})[data.grades?.[i]]||grade(scores[i]);bar.append(span);}
  bar.setAttribute('aria-label',scores.length+' of 5 positions played');
  $('dailyStatus').textContent=complete?'TODAY COMPLETE':scores.length?'IN PROGRESS':"TODAY'S CHALLENGE";
  $('solo').disabled=complete||!available;
  $('solo').textContent=complete?'Daily complete':!available?'Daily unavailable':data?'Continue today’s challenge →':'Play today’s five →';
  document.querySelector('.dailyTicket').classList.toggle('dailyLocked',complete);
 }
 function profile(p){syncClock(p);available=p.daily_available!==false;$('dailyStreak').textContent=p.streak+' DAY STREAK';progress(p.daily_progress);countdown();}
 function round(r){if(r.mode==='daily'&&r.day&&(!day||r.day>=day)){syncClock(r);available=true;progress(r);countdown();}}
 progress(null);$('solo').disabled=true;setInterval(countdown,1000);
 const marks=new WeakMap(),legalMoves=new WeakMap(),demoMoves=new WeakMap();
 function clearArrows(board){marks.delete(board);drawArrows(board,legalMoves.get(board)||[],demoMoves.get(board)||null);}
 function drawArrows(board,moves,demo=demoMoves.get(board)||null){
  legalMoves.set(board,moves);demoMoves.set(board,demo);
  moves=demo?[demo]:[...(arrows.checked?moves:[]),...(manual.checked?marks.get(board)||[]:[])];
  board.querySelector('.moveArrows')?.remove();if(!moves.length)return;
  const cells=Array.from(board.querySelectorAll('.square')),ns='http://www.w3.org/2000/svg',svg=document.createElementNS(ns,'svg');svg.setAttribute('viewBox','0 0 8 8');svg.setAttribute('class',demo?'moveArrows demoArrow':'moveArrows');svg.setAttribute('aria-hidden','true');
  const seen=new Set();
  for(const move of moves){const key=move.slice(0,4);if(seen.has(key))continue;seen.add(key);const from=cells.findIndex(e=>e.dataset.square===key.slice(0,2)),to=cells.findIndex(e=>e.dataset.square===key.slice(2,4));if(from<0||to<0)continue;
   const x=from%8+.5,y=Math.floor(from/8)+.5,X=to%8+.5,Y=Math.floor(to/8)+.5,dx=X-x,dy=Y-y;
   if(!dx&&!dy)continue;
   const knight=(Math.abs(dx)===1&&Math.abs(dy)===2)||(Math.abs(dx)===2&&Math.abs(dy)===1);
   // Long leg first, then a perpendicular short leg; other geometry is straight.
   const bend=knight?(Math.abs(dx)===2?[X,y]:[x,Y]):null;
   const [bx,by]=bend||[x,y],d=Math.hypot(X-bx,Y-by),ux=(X-bx)/d,uy=(Y-by)/d;
   const sx=bend?Math.sign(bx-x):ux,sy=bend?Math.sign(by-y):uy;
   const tipX=X-.09*ux,tipY=Y-.09*uy,baseX=tipX-.26*ux,baseY=tipY-.26*uy;
   const path=document.createElementNS(ns,'polyline');path.setAttribute('data-arrow',key);path.setAttribute('data-shape',knight?'knight':'straight');
   path.setAttribute('points',[[x+.12*sx,y+.12*sy],...(bend?[bend]:[]),[baseX,baseY]].map(p=>p.join(',')).join(' '));
   for(const [k,v] of Object.entries({fill:'none',stroke:demo?'#222':'#476b49','stroke-width':.15,'stroke-linecap':'round','stroke-linejoin':'round'}))path.setAttribute(k,v);svg.append(path);
   const head=document.createElementNS(ns,'polygon');head.setAttribute('points',[[tipX,tipY],[baseX-.15*uy,baseY+.15*ux],[baseX+.15*uy,baseY-.15*ux]].map(p=>p.join(',')).join(' '));head.setAttribute('fill',demo?'#222':'#476b49');svg.append(head);
  }board.append(svg);
 }
 function bindArrows(board){
  let from=null,shiftFrom=null;
  const square=e=>{const el=document.elementFromPoint(e.clientX,e.clientY)?.closest('[data-square]');return el?.closest('.board')===board?el:null;};
  function mark(a,b){if(demoMoves.get(board))return;if(!a||!b||a===b||!(/^[a-h][1-8]$/.test(a)&&/^[a-h][1-8]$/.test(b)))return;const m=a+b,list=marks.get(board)||[];marks.set(board,list.includes(m)?list.filter(x=>x!==m):[...list,m]);drawArrows(board,legalMoves.get(board)||[]);}
  board.addEventListener('contextmenu',e=>{if(manual.checked)e.preventDefault();});
  board.addEventListener('pointerdown',e=>{if(manual.checked&&e.button===2&&!demoMoves.get(board)){from=square(e)?.dataset.square;e.preventDefault();}});
  window.addEventListener('pointercancel',()=>{from=null;shiftFrom=null;});
  window.addEventListener('pointerup',e=>{if(e.button===2&&from){mark(from,square(e)?.closest('.board')===board?square(e)?.dataset.square:null);from=null;}});
  board.addEventListener('click',e=>{if(manual.checked&&e.shiftKey){e.stopImmediatePropagation();e.preventDefault();if(demoMoves.get(board)){shiftFrom=null;return;}const sq=e.target.closest('[data-square]')?.dataset.square;if(shiftFrom){mark(shiftFrom,sq);shiftFrom=null;}else shiftFrom=sq;}else if(e.detail&&marks.get(board)?.length){clearArrows(board);shiftFrom=null;}},true);
 }
 bindArrows($('board'));bindArrows($('roomBoard'));
 return {openSettings,profile,round,countdown,feedback,drawArrows,clearArrows};
})();
