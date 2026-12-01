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
 let day=null;
 function countdown(){if(!day)return;const end=Date.parse(day+'T00:00:00Z')+86400000,seconds=Math.max(0,Math.ceil((end-Date.now())/1000));if(seconds===0){$('dailyNext').textContent='A new edition is available. Reopen Play to refresh.';return;}const h=Math.floor(seconds/3600),m=Math.floor(seconds%3600/60),s=seconds%60;$('dailyNext').textContent='Next edition in '+[h,m,s].map(n=>String(n).padStart(2,'0')).join(':');}
 function grade(s){return s>=85?'good':s>=70?'okay':s>=35?'inaccuracy':'blunder';}
 function progress(data){const scores=data?.scores||[];const bar=$('dailyProgress');bar.replaceChildren();for(let i=0;i<5;i++){const span=document.createElement('span');if(i<scores.length)span.dataset.grade=data.grades?.[i]==='Best move'?'best':grade(scores[i]);bar.append(span);}bar.setAttribute('aria-label',scores.length+' of 5 positions played');$('dailyStatus').textContent=data?.finished?'TODAY COMPLETE':scores.length?'IN PROGRESS':"TODAY'S CHALLENGE";$('solo').textContent=data?.finished?'Review today’s results →':data?'Continue today’s challenge →':'Play today’s five →';}
 function profile(p){day=p.day;$('dailyStreak').textContent=p.streak+' DAY STREAK';progress(p.daily_progress);countdown();}
 function round(r){if(r.mode==='daily'){day=r.day;progress(r);countdown();}}
 progress(null);setInterval(countdown,1000);
 const marks=new WeakMap(),legalMoves=new WeakMap();
 function clearArrows(board){marks.delete(board);drawArrows(board,legalMoves.get(board)||[]);}
 function drawArrows(board,moves){
  legalMoves.set(board,moves);moves=[...(arrows.checked?moves:[]),...(manual.checked?marks.get(board)||[]:[])];
  board.querySelector('.moveArrows')?.remove();if(!moves.length)return;
  const cells=Array.from(board.querySelectorAll('.square')),ns='http://www.w3.org/2000/svg',svg=document.createElementNS(ns,'svg');svg.setAttribute('viewBox','0 0 8 8');svg.setAttribute('class','moveArrows');svg.setAttribute('aria-hidden','true');
  const seen=new Set();
  for(const move of moves){const key=move.slice(0,4);if(seen.has(key))continue;seen.add(key);const from=cells.findIndex(e=>e.dataset.square===key.slice(0,2)),to=cells.findIndex(e=>e.dataset.square===key.slice(2,4));if(from<0||to<0)continue;
   const x=from%8+.5,y=Math.floor(from/8)+.5,X=to%8+.5,Y=Math.floor(to/8)+.5,dx=X-x,dy=Y-y,d=Math.hypot(dx,dy),ux=dx/d,uy=dy/d;
   const tipX=X-.1*ux,tipY=Y-.1*uy,baseX=tipX-.24*ux,baseY=tipY-.24*uy;
   const line=document.createElementNS(ns,'line');for(const [k,v] of Object.entries({x1:x+.22*ux,y1:y+.22*uy,x2:baseX,y2:baseY,stroke:'#c99335','stroke-width':.12,'stroke-linecap':'round'}))line.setAttribute(k,v);svg.append(line);
   const head=document.createElementNS(ns,'polygon');head.setAttribute('points',[[tipX,tipY],[baseX-.13*uy,baseY+.13*ux],[baseX+.13*uy,baseY-.13*ux]].map(p=>p.join(',')).join(' '));head.setAttribute('fill','#c99335');svg.append(head);
  }board.append(svg);
 }
 function bindArrows(board){
  let from=null,shiftFrom=null;
  const square=e=>document.elementFromPoint(e.clientX,e.clientY)?.closest('[data-square]');
  function mark(a,b){if(!a||!b||a===b)return;const m=a+b,list=marks.get(board)||[];marks.set(board,list.includes(m)?list.filter(x=>x!==m):[...list,m]);drawArrows(board,legalMoves.get(board)||[]);}
  board.addEventListener('contextmenu',e=>{if(manual.checked)e.preventDefault();});
  board.addEventListener('pointerdown',e=>{if(manual.checked&&e.button===2){from=square(e)?.dataset.square; e.preventDefault();}});
  window.addEventListener('pointerup',e=>{if(e.button===2&&from){mark(from,square(e)?.closest('.board')===board?square(e)?.dataset.square:null);from=null;}});
  board.addEventListener('click',e=>{if(manual.checked&&e.shiftKey){e.stopImmediatePropagation();e.preventDefault();const sq=e.target.closest('[data-square]')?.dataset.square;if(shiftFrom){mark(shiftFrom,sq);shiftFrom=null;}else shiftFrom=sq;}else if(e.detail&&marks.get(board)?.length){clearArrows(board);shiftFrom=null;}},true);
 }
 bindArrows($('board'));bindArrows($('roomBoard'));
 return {openSettings,profile,round,feedback,drawArrows,clearArrows};
})();
