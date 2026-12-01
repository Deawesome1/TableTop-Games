'use strict';
// Original SVGs are vendored. Fit painted pixels, not transparent SVG margins.
window.BestMoveAppearance = (() => {
  const sets = {cburnett:'Classic (Cburnett)',merida:'Merida',chessnut:'Chessnut',fantasy:'Fantasy',spatial:'Spatial'};
  const boards = {sage:'Sage',green:'Tournament green',wood:'Walnut',blue:'Slate blue',gray:'Monochrome',sand:'Sandstone',purple:'Plum'};
  const sizes = {large:'Large',standard:'Standard',extra:'Extra large'};
  const defaults = {set:'cburnett',board:'sage',size:'large'};
  const has=(obj,key)=>Object.prototype.hasOwnProperty.call(obj,key);
  let prefs = {...defaults};
  try { const p=JSON.parse(localStorage.getItem('bestmove.appearance.v1')||'{}'); if(p&&has(sets,p.set))prefs.set=p.set;if(p&&has(boards,p.board))prefs.board=p.board;if(p&&has(sizes,p.size))prefs.size=p.size; } catch {}
  const cache = new Map(), pending=new Map();
  const srcFor=(p,set=prefs.set)=>'/static/pieces/'+set+'/'+(p===p.toUpperCase()?'w':'b')+p.toUpperCase()+'.svg';
  function load(src){if(pending.has(src))return pending.get(src);const promise=new Promise(resolve=>{const img=new Image();img.onload=()=>{try{cache.set(src,bounds(img));}catch{cache.set(src,{w:1,h:1,x:.5,y:.5});}resolve();};img.onerror=()=>resolve();img.src=src;});pending.set(src,promise);return promise;}
  function ready(){return Promise.all('KQRBNPkqrbnp'.split('').map(p=>load(srcFor(p))));}
  function bounds(img) {
    const n=256, canvas=document.createElement('canvas');canvas.width=canvas.height=n;
    const ctx=canvas.getContext('2d',{willReadFrequently:true});
    const aspect=(img.naturalWidth||n)/(img.naturalHeight||n),w=aspect>=1?n:n*aspect,h=aspect>=1?n/aspect:n;
    ctx.drawImage(img,(n-w)/2,(n-h)/2,w,h);
    const px=ctx.getImageData(0,0,n,n).data;let l=n,t=n,r=-1,b=-1;
    for(let y=0;y<n;y++)for(let x=0;x<n;x++)if(px[(y*n+x)*4+3]>20){l=Math.min(l,x);r=Math.max(r,x);t=Math.min(t,y);b=Math.max(b,y);}
    return r>=l?{w:(r-l+1)/n,h:(b-t+1)/n,x:(l+r+1)/(2*n),y:(t+b+1)/(2*n)}:{w:1,h:1,x:.5,y:.5};
  }
  function fit(img) {
    const src=img.getAttribute('src');let box=cache.get(src);if(!box){if(!img.complete||!img.naturalWidth)return;try{box=bounds(img);}catch{box={w:1,h:1,x:.5,y:.5};}cache.set(src,box);}
    const isPawn=img.dataset.piece.toLowerCase()==='p';
    const target=({standard:isPawn?.67:.78,large:isPawn?.78:.92,extra:isPawn?.87:.97})[prefs.size];
    const scale=target/Math.max(box.w,box.h);
    img.style.setProperty('--piece-scale',String(scale));
    img.style.setProperty('--piece-x',String((0.5-box.x)*100)+'%');
    img.style.setProperty('--piece-y',String((0.5-box.y)*100)+'%');
    img.classList.add('fitted');
  }
  function setSource(img) {
    const p=img.dataset.piece;
    const source=srcFor(p);
    if(img.getAttribute('src')!==source){img.classList.remove('fitted');img.src=source;}fit(img);
  }
  function piece(p) {
    const img=document.createElement('img');img.dataset.piece=p;img.alt='';img.draggable=false;img.className='chess-piece';
    img.addEventListener('load',()=>fit(img));
    img.addEventListener('error',()=>{const fallback='/pieces/'+p+'.svg';if(img.getAttribute('src')!==fallback)img.src=fallback;});
    setSource(img);return img;
  }
  function apply() {
    document.documentElement.dataset.boardTheme=prefs.board;
    for(const img of document.querySelectorAll('img[data-piece]'))setSource(img);
    try{localStorage.setItem('bestmove.appearance.v1',JSON.stringify(prefs));}catch{}
  }
  function controls(id,choices,key){const el=document.getElementById(id);for(const [value,label] of Object.entries(choices)){const opt=document.createElement('option');opt.value=value;opt.textContent=label;el.append(opt);}el.value=prefs[key];el.addEventListener('change',()=>{if(has(choices,el.value)){prefs[key]=el.value;if(key==='set')ready().then(apply);else apply();}});}
  function init(){controls('pieceSet',sets,'set');controls('boardSet',boards,'board');controls('pieceSize',sizes,'size');const preview=document.getElementById('appearancePreview');['r','n','b','q','K','B','N','P'].forEach((p,i)=>{const el=document.createElement('div');el.className='square '+((Math.floor(i/4)+i%4)%2?'dark':'light');el.append(piece(p));preview.append(el);});apply();}
  init();ready();return {piece,ready};
})();
