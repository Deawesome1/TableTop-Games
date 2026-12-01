'use strict';
// The intro is a temporary visual layer. Gameplay squares are never scaled or animated.
window.BestMoveHero=(()=>{
 const $=id=>document.getElementById(id);
 const hero=$('heroBoard'),floats=$('heroFloat');
 const pieces=[['N',8,28],['r',91,22],['B',7,67],['q',91,70],['p',18,93],['K',82,91],['n',22,8],['P',78,8]];
 let overlay=null,animations=[];
 for(let y=0;y<8;y++)for(let x=0;x<8;x++){
  const s=document.createElement('div');s.className='square '+((x+y)%2?'dark':'light');hero.append(s);
 }
 pieces.forEach(([p,x,y],i)=>{
  const el=document.createElement('div');el.className='heroFloatPiece';el.dataset.stagedPiece=p;
  el.style.setProperty('--fx',x+'%');el.style.setProperty('--fy',y+'%');el.style.setProperty('--delay',(-i*.61)+'s');
  el.append(window.BestMoveAppearance.piece(p));floats.append(el);
 });
 function enabled(){return $('motionSetting').checked&&!matchMedia('(prefers-reduced-motion: reduce)').matches&&typeof Element.prototype.animate==='function';}
 const plain=r=>({left:r.left,top:r.top,width:r.width,height:r.height});
 function capture(){
  const rect=plain(hero.getBoundingClientRect());
  if(rect.width<1||rect.height<1)return null;
  const sources=Array.from(floats.children,el=>({piece:el.dataset.stagedPiece,rect:plain(el.getBoundingClientRect())}));
  return {rect,sources};
 }
 function cleanup(){for(const a of animations)a.cancel();animations=[];overlay?.remove();overlay=null;}
 function animate(el,keyframes,options){const a=el.animate(keyframes,{fill:'both',...options});animations.push(a);return a;}
 async function settle(list,ms){if(!list.length)return;let timeout;try{await Promise.race([Promise.all(list.map(a=>a.finished.catch(()=>{}))),new Promise(resolve=>{timeout=setTimeout(resolve,ms);})]);}finally{clearTimeout(timeout);}}
 async function play(captured,target,round,budget){
  cleanup();
  if(!enabled()||budget<160)return;
  const initial=captured.rect,final=plain(target.getBoundingClientRect());
  if(!final.width||!final.height)return;
  // Clone the fully resolved board. Coordinates, orientation, colors and selected
  // artwork match the actual round, including promotions or missing pieces.
  overlay=document.createElement('div');overlay.id='introOverlay';overlay.setAttribute('aria-hidden','true');overlay.inert=true;
  const board=target.cloneNode(true);board.removeAttribute('id');board.removeAttribute('role');board.removeAttribute('aria-label');board.querySelectorAll('button').forEach(button=>button.tabIndex=-1);board.classList.add('introBoard');
  board.style.left=initial.left+'px';board.style.top=initial.top+'px';board.style.width=initial.width+'px';board.style.height=initial.height+'px';
  // Scale the border with the board so the final tile geometry matches.
  const border=parseFloat(getComputedStyle(target).borderTopWidth)||4;
  board.style.borderWidth=(border*initial.width/final.width)+'px';
  overlay.append(board);document.body.append(overlay);
  const pool=captured.sources.slice(),flight=[];
  const flyDuration=Math.round(budget*.57),zoomDuration=Math.round(budget*.32),stagger=Math.round(budget*.07);
  const cells=Array.from(board.querySelectorAll('.square'));
  cells.forEach((square,index)=>{
   const img=square.querySelector('img[data-piece]');if(!img)return;
   const targetRect=plain(square.getBoundingClientRect());
   const match=pool.findIndex(x=>x.piece===img.dataset.piece);
   let from;
   if(match>=0){from=pool.splice(match,1)[0].rect;}
   else{
    const angle=((index*137.508)%360)*Math.PI/180;
    const distance=initial.width*.64;
    const size=targetRect.width;
    from={left:initial.left+initial.width/2+Math.cos(angle)*distance-size/2,top:initial.top+initial.height/2+Math.sin(angle)*distance-size/2,width:size,height:size};
   }
   const wrap=document.createElement('span');wrap.className='flightPiece';img.replaceWith(wrap);wrap.append(img);
   const x=from.left+from.width/2-targetRect.left-targetRect.width/2,y=from.top+from.height/2-targetRect.top-targetRect.height/2;
   const scale=from.width/targetRect.width;
   flight.push(animate(wrap,[{transform:'translate('+x+'px,'+y+'px) scale('+scale+')',opacity:match>=0?1:0},{transform:'translate(0px,0px) scale(1)',opacity:1}],{duration:flyDuration,delay:Math.round((index%8)/7*stagger),easing:'cubic-bezier(.18,.75,.2,1)'}));
  });
  // Decorative pieces absent from the target position fade without changing
  // the real board. They use the same piece renderer and proportions.
  for(const source of pool){
   const el=document.createElement('span');el.className='heroFloatPiece';el.style.left=source.rect.left+'px';el.style.top=source.rect.top+'px';el.style.width=source.rect.width+'px';el.style.height=source.rect.height+'px';el.style.transform='none';el.append(window.BestMoveAppearance.piece(source.piece));overlay.append(el);
   flight.push(animate(el,[{opacity:1,transform:'translate(0,0)'},{opacity:0,transform:'translate(0,-12px)'}],{duration:flyDuration,easing:'ease-out'}));
  }
  await settle(flight,flyDuration+stagger+30);
  const dx=final.left-initial.left,dy=final.top-initial.top,scale=final.width/initial.width;
  const zoom=animate(board,[{transform:'translate(0px,0px) scale(1)'},{transform:'translate('+dx+'px,'+dy+'px) scale('+scale+')'}],{duration:zoomDuration,easing:'cubic-bezier(.22,.75,.2,1)'});
  await settle([zoom],zoomDuration+25);
 }
 return {enabled,capture,play,cleanup};
})();
