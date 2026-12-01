'use strict';
window.BestMoveHero=(()=>{
 const $=id=>document.getElementById(id),stage=$('heroStage'),hero=$('heroBoard'),ring=$('heroFloat'),host=stage.parentElement;
 const inventory='rnbqkbnrppppppppRNBQKBNRPPPPPPPP'.split('');
 let active=false,animations=[],placeholder=null,sceneRect=null,exhibition=[],last=-1,previousBoard=null;
 const cells=[];
 for(let i=0;i<64;i++){const s=document.createElement('div');s.className='square '+((Math.floor(i/8)+i%8)%2?'dark':'light');hero.append(s);cells.push(s);}
 function addPiece(p,i){
  const el=document.createElement('div');el.className='heroFloatPiece';el.dataset.stagedPiece=p;
  el.style.setProperty('--delay',(-i*.37)+'s');el.append(window.BestMoveAppearance.piece(p));ring.append(el);return el;
 }
 function resetRing(){ring.replaceChildren();inventory.forEach(addPiece);layout();}
 const rect=el=>{const r=el.getBoundingClientRect();return {left:r.left,top:r.top,width:r.width,height:r.height};};
 function layout(){
  const b=rect(hero),s=rect(stage);if(!b.width)return;
  const size=b.width/8*.88, gap=Math.max(3,size*.17),offset=b.width/2+size/2+gap;
  Array.from(ring.children).forEach((el,i)=>{
   const side=Math.floor(i/8)%4,slot=i%8,t=(slot-3.5)*b.width/8;
   let x=side===0?t:side===1?offset:side===2?-t:-offset;
   let y=side===0?-offset:side===1?t:side===2?offset:-t;
   if(i>=32){x+=side%2?size:0;y+=side%2?0:size;}
   el.style.left=(b.left-s.left+b.width/2+x)+'px';el.style.top=(b.top-s.top+b.height/2+y)+'px';el.style.width=size+'px';
  });
 }
 function renderFen(fen){
  const arr=[];for(const c of fen.split(' ')[0]){if(c==='/')continue;if(/[1-8]/.test(c))arr.push(...Array(+c).fill(null));else arr.push(c);}
  if(arr.length!==64)return;
  cells.forEach((cell,i)=>{const p=arr[i],img=cell.querySelector('img');if(img?.dataset.piece===p)return;cell.replaceChildren();if(p)cell.append(window.BestMoveAppearance.piece(p));});
 }
 const fallback=[
 'rnbqkbnr/pppp1ppp/8/4p3/4P3/5N2/PPPP1PPP/RNBQKB1R b KQkq - 1 2',
 'rnbqkb1r/ppp2ppp/4pn2/3p4/3P4/2P2N2/PP2PPPP/RNBQKB1R w KQkq - 1 4',
 'r1bqkbnr/pppp1ppp/2n5/4p3/2B1P3/5N2/PPPP1PPP/RNBQK2R b KQkq - 3 3'
 ];
 function rotate(){
  if(active||document.hidden||!document.body.classList.contains('atHome'))return;
  const list=exhibition.length?exhibition:fallback;
  let n=Math.floor(Math.random()*list.length);if(n===last&&list.length>1)n=(n+1)%list.length;last=n;renderFen(list[n]);
 }
 resetRing();rotate();
 fetch('/api/exhibition').then(r=>r.ok?r.json():null).then(d=>{if(d?.positions?.length){exhibition=d.positions;rotate();}}).catch(()=>{});
 setInterval(rotate,4200);
 if(window.ResizeObserver)new ResizeObserver(()=>{if(!active)layout();}).observe(stage);
 window.addEventListener('resize',()=>{if(!active)layout();});
 function enabled(){return $('motionSetting').checked&&!matchMedia('(prefers-reduced-motion: reduce)').matches&&typeof Element.prototype.animate==='function';}
 function animate(el,keyframes,options){const a=el.animate(keyframes,{fill:'both',...options});animations.push(a);return a;}
 async function settle(list,ms){if(!list.length)return;let timer;try{await Promise.race([Promise.all(list.map(a=>a.finished.catch(()=>{}))),new Promise(r=>timer=setTimeout(r,ms))]);}finally{clearTimeout(timer);}}
 function prepare(previous){
  if(active||!enabled())return null;
  let sr=rect(stage),br=rect(hero);
  if(previous){
   const old=rect(previous);if(!old.width)return null;
   const side=Math.min(old.width*.72,innerWidth*.68,innerHeight*.64);
   br={left:old.left+(old.width-side)/2,top:old.top+(old.height-side)/2,width:side,height:side};
   // Preserve the previous position and board orientation until the next pieces arrive.
   cells.forEach((cell,i)=>{const source=previous.querySelectorAll('.square')[i],img=source?.querySelector('img[data-piece]');cell.replaceChildren();if(img)cell.append(img.cloneNode());});
   sr={left:0,top:0,width:innerWidth,height:innerHeight};
  }else if(!br.width)return null;
  active=true;placeholder=document.createElement('div');placeholder.id='heroPlaceholder';placeholder.setAttribute('aria-hidden','true');placeholder.style.height=sr.height+'px';if(previous)placeholder.hidden=true;stage.before(placeholder);
  // Reparent the actual stage, not a screenshot or replacement overlay.
  const oldRects=previous?null:Array.from(ring.children,rect);
  document.body.append(stage);stage.classList.add('heroFlight');
  Object.assign(stage.style,{left:sr.left+'px',top:sr.top+'px',width:sr.width+'px',height:sr.height+'px'});
  Object.assign(hero.style,{position:'absolute',left:(br.left-sr.left)+'px',top:(br.top-sr.top)+'px',width:br.width+'px',height:br.height+'px'});
  sceneRect=br;
  if(oldRects){Array.from(ring.children).forEach((el,i)=>{const r=oldRects[i];el.style.left=(r.left-sr.left+r.width/2)+'px';el.style.top=(r.top-sr.top+r.height/2)+'px';el.style.width=r.width+'px';});}
  else layout();
  if(previous){
   const o=rect(previous),ratio=o.width/br.width;previousBoard=previous;previous.style.visibility='hidden';
   animate(hero,[{transform:'translate('+(o.left-br.left)+'px,'+(o.top-br.top)+'px) scale('+ratio+')'},{transform:'none'}],{duration:260,easing:'ease-out'});
   animate(ring,[{opacity:0},{opacity:1}],{duration:260});
  }
  return {previous:!!previous};
 }
 function cleanup(){
  if(!active)return;
  for(const a of animations)a.cancel();animations=[];
  stage.classList.remove('heroFlight');stage.removeAttribute('style');hero.removeAttribute('style');
  if(placeholder?.parentNode){placeholder.replaceWith(stage);}else host.append(stage);
  placeholder=null;active=false;sceneRect=null;if(previousBoard){previousBoard.style.removeProperty('visibility');previousBoard=null;}
  cells.forEach(c=>c.replaceChildren());resetRing();const list=exhibition.length?exhibition:fallback;renderFen(list[Math.max(0,last)%list.length]);layout();
 }
 async function play(prepared,target,budget){
  if(!active||budget<220)return;
  const final=rect(target),initial=sceneRect;if(!final.width)return;
  // Freeze the existing stage; all flight sources are real visible inventory nodes.
  if(prepared.previous)await settle(animations.slice(),Math.min(280,budget*.14));
  const targets=Array.from(target.querySelectorAll('.square'));
  if(targets.length!==64)return;
  const duration=Math.round(budget*.53),stagger=Math.round(budget*.055),zoomTime=Math.round(budget*.23);
  const fade=[];
  cells.forEach(c=>{const img=c.querySelector('img');if(img)fade.push(animate(img,[{opacity:1},{opacity:0}],{duration:130}));});
  await settle(fade,145);
  cells.forEach(c=>c.replaceChildren());
  // A promoted piece may exceed the initial inventory; stage its extra copy at
  // the perimeter before the pull begins rather than conjuring it on a square.
  const wanted=targets.map(c=>c.querySelector('img[data-piece]')?.dataset.piece||null);
  const count={};wanted.filter(Boolean).forEach(p=>count[p]=(count[p]||0)+1);
  for(const [p,n] of Object.entries(count)){let have=Array.from(ring.children).filter(el=>el.dataset.stagedPiece===p).length;while(have++<n){const el=addPiece(p,ring.children.length);el.style.opacity='1';const base=ring.children[(ring.children.length-1)%32];el.style.left=base.style.left;el.style.top=base.style.top;el.style.width=base.style.width;}}
  const pool=Array.from(ring.children),flight=[];
  wanted.forEach((p,i)=>{
   if(!p)return;
   const k=pool.findIndex(el=>el.dataset.stagedPiece===p);if(k<0)return;
   const el=pool.splice(k,1)[0],from=rect(el),cell=cells[i];
   el.className='pulledPiece';el.removeAttribute('style');cell.append(el);
   const to=rect(el),dx=from.left+from.width/2-to.left-to.width/2,dy=from.top+from.height/2-to.top-to.height/2,scale=from.width/to.width;
   flight.push(animate(el,[{transform:'translate('+dx+'px,'+dy+'px) scale('+scale+')'},{transform:'translate('+dx*.36+'px,'+dy*.36+'px) scale('+(1+(scale-1)*.36)+')',offset:.55},{transform:'none'}],{duration,delay:i%8/7*stagger,easing:'cubic-bezier(.33,.04,.2,1)'}));
  });
  for(const el of pool)flight.push(animate(el,[{opacity:1},{opacity:0}],{duration:duration*.7}));
  await settle(flight,duration+stagger+25);
  const dx=final.left-initial.left,dy=final.top-initial.top,scale=final.width/initial.width;
  const zoom=animate(hero,[{transform:'none'},{transform:'translate('+dx+'px,'+dy+'px) scale('+scale+')'}],{duration:zoomTime,easing:'cubic-bezier(.25,.75,.2,1)'});
  await settle([zoom],zoomTime+20);
 }
 return {enabled,prepare,play,cleanup};
})();
