'use strict';
window.BestMoveRooms=(()=>{
 const $=id=>document.getElementById(id);
 let state=null,poll=null,selected=null,pending=false,generation=0,watchOnly=false;
 const squares=new Map(),files='abcdefgh';
 async function request(path,body){const opts=body===undefined?{}:{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)};const r=await fetch('/api/rooms'+path,opts);const data=await r.json();if(!r.ok)throw Error(typeof data.detail==='string'?data.detail:'Room request failed.');return data;}
 function parseCode(value){const t=value.trim();try{return new URL(t).searchParams.get('room')||'';}catch{return t;}}
 function status(s){$('roomStatus').textContent=s;}
 function stop(){clearInterval(poll);poll=null;generation++;state=null;pending=false;selected=null;}
 function open(){stop();page('rooms');$('roomLobby').hidden=false;$('roomGame').hidden=true;$('roomLobbyStatus').textContent='';}
 function boardMap(fen){const m={};fen.split(' ')[0].split('/').forEach((row,i)=>{let f=0;for(const c of row){if(/[1-8]/.test(c))f+=+c;else m[files[f++]+(8-i)]=c;}});return m;}
 function render(){
  if(!state)return;
  const white=state.role!=='black'||watchOnly,board=boardMap(state.fen),legal=watchOnly?[]:state.legal;
  if($('roomBoard').dataset.orientation!==String(white)||squares.size!==64){
   squares.clear();$('roomBoard').replaceChildren();$('roomBoard').dataset.orientation=String(white);
   for(let y=0;y<8;y++)for(let x=0;x<8;x++){const f=white?x:7-x,r=white?8-y:y+1,sq=files[f]+r,el=document.createElement('button');el.type='button';el.className='square '+((f+r)%2===0?'light':'dark');el.dataset.square=sq;el.addEventListener('click',()=>pick(sq));squares.set(sq,el);$('roomBoard').append(el);}
  }
  for(const [sq,el] of squares){const p=board[sq],img=el.querySelector('img[data-piece]');if(img&&img.dataset.piece!==p)img.remove();if(p&&!el.querySelector('img'))el.append(window.BestMoveAppearance.piece(p));el.setAttribute('aria-label',sq+(p?' '+p:''));el.classList.toggle('occupied',!!p);el.classList.toggle('selected',sq===selected);el.classList.toggle('legal',$('legalHints').checked&&!!selected&&legal.some(m=>m.startsWith(selected+sq)));}
  window.BestMoveClub.drawArrows($('roomBoard'),selected?legal.filter(m=>m.startsWith(selected)):[]);
  $('roomTurn').textContent=state.status==='waiting'?'Waiting for a friend':state.outcome?'Game over · '+state.outcome:state.turn+' to move'+(state.check?' · Check':'');
  $('roomRole').textContent=watchOnly||state.role==='spectator'?'Spectating':('You play '+state.role);
  $('roomResign').disabled=watchOnly||state.role==='spectator'||state.status!=='playing';
  $('roomMoves').textContent=state.moves.map((m,i)=>(i%2?'':Math.floor(i/2)+1+'. ')+m).join(' ');
 }
 async function refresh(){
  if(!state||pending||document.hidden)return;
  const code=state.id,gen=generation;
  try{const next=await request('/'+code);if(gen!==generation||pending)return;if(next.version!==state.version||next.status!==state.status||next.role!==state.role){state=next;selected=null;window.BestMoveClub.clearArrows($('roomBoard'));render();}status('');}catch(e){if(gen===generation)status('Connection interrupted. Reconnecting…');}
 }
 async function enter(code,join=false,watch=false){
  const gen=++generation;
  clearInterval(poll);pending=true;
  try{await fetch('/api/me');await window.BestMoveAppearance.ready();const r=await request('/'+encodeURIComponent(code)+(join?'/join':''),join?{}:undefined);if(gen!==generation)return;watchOnly=watch;state=r;selected=null;show();}catch(e){if(gen===generation)$('roomLobbyStatus').textContent=e.message;}finally{if(gen===generation)pending=false;}
 }
 function show(){page('rooms');$('roomLobby').hidden=true;$('roomGame').hidden=false;render();clearInterval(poll);poll=setInterval(refresh,850);}
 async function pick(sq){
  if(!state||pending||watchOnly)return;
  const legal=state.legal;
  if(sq===selected){selected=null;render();return;}
  const possible=legal.filter(m=>m.slice(0,4)===selected+sq);
  if(!possible.length){selected=legal.some(m=>m.slice(0,2)===sq)?sq:null;render();return;}
  const m=possible.find(m=>m.length===4)||possible.find(m=>m[4]===$('roomPromotion').value)||possible[0];
  const gen=generation;pending=true;
  try{const r=await request('/'+state.id+'/move',{move:m,version:state.version});if(gen!==generation)return;state=r;selected=null;window.BestMoveClub.clearArrows($('roomBoard'));render();status('');}catch(e){if(gen===generation)status(e.message);}finally{if(gen===generation)pending=false;}
 }
 $('roomsBtn').onclick=$('friendPlay').onclick=open;
 $('createRoom').onclick=async()=>{if(pending)return;pending=true;const gen=++generation;try{await fetch('/api/me');await window.BestMoveAppearance.ready();const r=await request('',{});if(gen!==generation)return;state=r;watchOnly=false;show();}catch(e){if(gen===generation)$('roomLobbyStatus').textContent=e.message;}finally{if(gen===generation)pending=false;}};
 $('joinRoomForm').onsubmit=e=>{e.preventDefault();enter(parseCode($('roomCode').value),true,false);};
 $('watchRoom').onclick=()=>enter(parseCode($('roomCode').value),false,true);
 $('leaveRoom').onclick=open;
 $('roomResign').onclick=async()=>{if(!state||pending||!confirm('Resign this game?'))return;const gen=generation;pending=true;try{const r=await request('/'+state.id+'/resign',{});if(gen===generation){state=r;selected=null;render();}}catch(e){if(gen===generation)status(e.message);}finally{if(gen===generation)pending=false;}};
 async function copy(watch){if(!state)return;const u=new URL(location.origin+'/');u.searchParams.set('room',state.id);u.searchParams.set('watch',watch?'1':'0');try{await navigator.clipboard.writeText(u.href);status('Link copied.');}catch{status(u.href);}}
 $('copyInvite').onclick=()=>copy(false);$('copyWatch').onclick=()=>copy(true);
 document.addEventListener('bestmove-settings',()=>{if(state)render();});
 const query=new URLSearchParams(location.search);if(query.has('room')){open();$('roomCode').value=query.get('room');if(query.get('watch')==='1')enter(query.get('room'),false,true);else $('roomLobbyStatus').textContent='Join as player to take the available seat.';}
 return {stop};
})();
