'use strict';
window.BestMoveClub=(()=>{
 const $=id=>document.getElementById(id);
 const panel=$('appearancePanel');
 const pref=(key,otherwise)=>{try{const v=localStorage.getItem(key);return v===null?otherwise:v==='on';}catch{return otherwise;}};
 function save(key,value){try{localStorage.setItem(key,value?'on':'off');}catch{}}
 const sound=$('soundSetting'),motion=$('motionSetting'),clock=$('timedPractice');
 sound.checked=pref('bestmove.sound',false);motion.checked=pref('bestmove.ambient',!matchMedia('(prefers-reduced-motion: reduce)').matches);clock.checked=pref('bestmove.timedPractice',true);
 function ambient(){document.documentElement.dataset.ambient=motion.checked?'on':'off';}
 ambient();motion.onchange=()=>{save('bestmove.ambient',motion.checked);ambient();};
 clock.onchange=()=>save('bestmove.timedPractice',clock.checked);
 let audio=null;
 function unlock(){if(!sound.checked)return;try{const AC=window.AudioContext||window.webkitAudioContext;if(AC){audio ||= new AC();if(audio.state==='suspended')audio.resume().catch(()=>{});}}catch{}}
 sound.onchange=()=>{save('bestmove.sound',sound.checked);unlock();};
 document.addEventListener('pointerdown',unlock,{passive:true});
 function feedback(grade){if(!sound.checked||!audio||audio.state!=='running')return;try{const t=audio.currentTime;const tones=grade==='Best move'?[440,660]:[grade==='Blunder'?220:350];tones.forEach((hz,i)=>{const o=audio.createOscillator(),g=audio.createGain();o.type='sine';o.frequency.value=hz;const at=t+i*.09;g.gain.setValueAtTime(.001,at);g.gain.exponentialRampToValueAtTime(.055,at+.012);g.gain.exponentialRampToValueAtTime(.001,at+.12);o.connect(g);g.connect(audio.destination);o.start(at);o.stop(at+.13);});}catch{}}
 function section(name){const appearance=name==='appearance';$('generalSettings').hidden=appearance;$('appearanceSettings').hidden=!appearance;$('settingsGeneral').setAttribute('aria-pressed',String(!appearance));$('settingsAppearance').setAttribute('aria-pressed',String(appearance));}
 function openSettings(name='general'){section(name);if(!panel.open)panel.showModal();}
 $('settingsBtn').onclick=()=>openSettings();$('closeSettings').onclick=$('doneSettings').onclick=()=>panel.close();$('settingsGeneral').onclick=()=>section('general');$('settingsAppearance').onclick=()=>section('appearance');
 panel.addEventListener('click',e=>{if(e.target===panel){const r=panel.getBoundingClientRect();if(e.clientX<r.left||e.clientX>r.right||e.clientY<r.top||e.clientY>r.bottom)panel.close();}});
 let day=null;
 function countdown(){if(!day)return;const end=Date.parse(day+'T00:00:00Z')+86400000,seconds=Math.max(0,Math.ceil((end-Date.now())/1000));if(seconds===0){$('dailyNext').textContent='A new edition is available. Reopen Play to refresh.';return;}const h=Math.floor(seconds/3600),m=Math.floor(seconds%3600/60),s=seconds%60;$('dailyNext').textContent='Next edition in '+[h,m,s].map(n=>String(n).padStart(2,'0')).join(':');}
 function grade(s){return s===100?'best':s>=85?'good':s>=70?'okay':s>=35?'inaccuracy':'blunder';}
 function progress(data){const scores=data?.scores||[];const bar=$('dailyProgress');bar.replaceChildren();for(let i=0;i<5;i++){const span=document.createElement('span');if(i<scores.length)span.dataset.grade=grade(scores[i]);bar.append(span);}bar.setAttribute('aria-label',scores.length+' of 5 positions played');$('dailyStatus').textContent=data?.finished?'TODAY COMPLETE':scores.length?'IN PROGRESS':"TODAY'S CHALLENGE";$('solo').textContent=data?.finished?'Review today’s results →':data?'Continue today’s challenge →':'Play today’s five →';}
 function profile(p){day=p.day;$('dailyStreak').textContent=p.streak+' DAY STREAK';progress(p.daily_progress);countdown();}
 function round(r){if(r.mode==='daily'){day=r.day;progress(r);countdown();}}
 progress(null);setInterval(countdown,1000);
 return {openSettings,profile,round,feedback};
})();
