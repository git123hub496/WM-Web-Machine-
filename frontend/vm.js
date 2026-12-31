(() => {
  const status=document.getElementById('status'), screen=document.getElementById('screen');
  const id=location.pathname.split('/')[2]; let rfb=null, locked=false;
  function fail(message){status.textContent='Display error: '+message;status.title=message;}
  async function release(){try{navigator.keyboard?.unlock?.()}catch{}locked=false;if(document.fullscreenElement){try{await document.exitFullscreen()}catch{}}status.textContent='Keyboard released';}
  async function connect(){
    status.textContent='Checking VM and loading display client…';
    try{
      const res=await fetch('/api/vms/'+id+'/logs');
      if(!res.ok)throw new Error('AVM could not read VM status (HTTP '+res.status+')');
      const vm=await res.json();
      if(vm.status!=='running')throw new Error('QEMU is not running. Check the VM error log in AVM.');
      const list=await fetch('/api/vms');
      if(!list.ok)throw new Error('Could not read VM connection details (HTTP '+list.status+')');
      const current=(await list.json()).find(v=>v.id===id);
      if(!current||!current.wsport)throw new Error('VM has no VNC WebSocket port. Stop and start the VM again.');
      status.textContent='Loading VNC display client…';
      let RFB;
      try { ({default:RFB}=await import('/novnc/core/rfb.js')); }
      catch(e){throw new Error("Could not load AVM's noVNC browser files. Install them with: sudo apt-get update && sudo apt-get install -y novnc, then restart AVM. "+(e?.message||e));}
      const url='ws://'+location.hostname+':'+current.wsport;
      status.textContent='Connecting to VM display at '+url+'…';
      rfb=new RFB(screen,url);
      // QEMU's built-in VNC server does not implement the ExtendedDesktopSize
      // protocol needed for remote desktop resizing. Ask noVNC to scale locally
      // instead of sending SetDesktopSize requests that QEMU will reject.
      rfb.scaleViewport=true;
      rfb.resizeSession=false;
      rfb.showDotCursor=true;
      rfb.addEventListener('connect',()=>status.textContent='Connected · click the desktop to send input');
      rfb.addEventListener('disconnect',e=>fail('VNC disconnected'+(e.detail?.clean?' cleanly':'; check QEMU log and WebSocket port '+current.wsport)));
      rfb.addEventListener('securityfailure',e=>fail('VNC security error: '+(e.detail?.reason||'unknown')));
      rfb.addEventListener('credentialsrequired',()=>fail('VNC requires credentials, but AVM has not configured them.'));
    }catch(e){fail(e?.message||String(e));}
  }
  document.getElementById('full')?.addEventListener('click',async()=>{try{await document.documentElement.requestFullscreen()}catch(e){fail(e.message)}});
  document.getElementById('grab')?.addEventListener('click',async()=>{
    try{if(!document.fullscreenElement)await document.documentElement.requestFullscreen();if(!navigator.keyboard?.lock)throw new Error('Keyboard Lock API unavailable');await navigator.keyboard.lock(['MetaLeft','MetaRight','ControlLeft','ControlRight','AltLeft','AltRight','Escape']);locked=true;status.textContent='Keyboard capture requested; host-reserved shortcuts may still be intercepted.';screen.focus()}
    catch(e){fail('Keyboard capture unavailable: '+e.message)}
  });
  document.getElementById('release')?.addEventListener('click',release);
  window.addEventListener('keydown',e=>{if(e.ctrlKey&&e.altKey&&e.shiftKey&&e.code==='Escape'){e.preventDefault();e.stopImmediatePropagation();release()}},true);
  window.addEventListener('blur',()=>{if(locked){try{navigator.keyboard?.unlock?.()}catch{}locked=false}});
  document.addEventListener('fullscreenchange',()=>{if(!document.fullscreenElement&&locked){try{navigator.keyboard?.unlock?.()}catch{}locked=false}});
  connect();
})();