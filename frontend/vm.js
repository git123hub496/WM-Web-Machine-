import RFB from 'https://cdn.jsdelivr.net/npm/@novnc/novnc@1.5.0/core/rfb.js';
(() => {
  const status=document.getElementById('status'), screen=document.getElementById('screen');
  const id=location.pathname.split('/')[2]; let rfb=null, locked=false;
  async function release(){try{navigator.keyboard?.unlock?.()}catch{} locked=false;if(document.fullscreenElement){try{await document.exitFullscreen()}catch{}}status.textContent='Keyboard released';}
  async function connect(){
    try{
      const res=await fetch('/api/vms');if(!res.ok)throw new Error('Could not read VM status');
      const vm=(await res.json()).find(v=>v.id===id);if(!vm)throw new Error('VM not found');
      if(vm.status!=='running'||!vm.wsport){status.textContent='VM is stopped. Start it in the management window.';return}
      rfb=new RFB(screen,'ws://'+location.hostname+':'+vm.wsport);
      rfb.scaleViewport=true;rfb.resizeSession=true;rfb.showDotCursor=true;
      rfb.addEventListener('connect',()=>status.textContent='Connected · click the desktop to send input');
      rfb.addEventListener('disconnect',()=>status.textContent='Disconnected from VM display');
      rfb.addEventListener('securityfailure',e=>status.textContent='VNC security error: '+(e.detail?.reason||'unknown'));
    }catch(e){status.textContent=e.message}
  }
  document.getElementById('full')?.addEventListener('click',async()=>{try{await document.documentElement.requestFullscreen()}catch(e){status.textContent=e.message}});
  document.getElementById('grab')?.addEventListener('click',async()=>{
    try{if(!document.fullscreenElement)await document.documentElement.requestFullscreen();if(!navigator.keyboard?.lock)throw new Error('Keyboard Lock API unavailable');await navigator.keyboard.lock(['MetaLeft','MetaRight','ControlLeft','ControlRight','AltLeft','AltRight','Escape']);locked=true;status.textContent='Keyboard capture requested; host-reserved shortcuts may still be intercepted.';screen.focus()}
    catch(e){status.textContent='Keyboard capture unavailable: '+e.message}
  });
  document.getElementById('release')?.addEventListener('click',release);
  window.addEventListener('keydown',e=>{if(e.ctrlKey&&e.altKey&&e.shiftKey&&e.code==='Escape'){e.preventDefault();e.stopImmediatePropagation();release()}},true);
  window.addEventListener('blur',()=>{if(locked){try{navigator.keyboard?.unlock?.()}catch{}locked=false}});
  document.addEventListener('fullscreenchange',()=>{if(!document.fullscreenElement&&locked){try{navigator.keyboard?.unlock?.()}catch{}locked=false}});
  connect();
})();