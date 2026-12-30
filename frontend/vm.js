(() => {
  const state = document.getElementById('state');
  let locked = false;
  const escapeCombo = e => e.ctrlKey && e.altKey && e.shiftKey && e.code === 'Escape';
  async function release() {
    try { if (navigator.keyboard?.unlock) navigator.keyboard.unlock(); } catch {}
    locked = false;
    if (document.fullscreenElement) { try { await document.exitFullscreen(); } catch {} }
    state.textContent = 'Keyboard released. Fullscreen exited.';
  }
  document.getElementById('full').addEventListener('click', async () => {
    try { await document.documentElement.requestFullscreen(); state.textContent='Fullscreen enabled. Use Ctrl+Alt+Shift+Escape to release.'; }
    catch (e) { state.textContent='Fullscreen request was blocked: '+e.message; }
  });
  document.getElementById('grab').addEventListener('click', async () => {
    try {
      if (!document.fullscreenElement) await document.documentElement.requestFullscreen();
      if (!navigator.keyboard?.lock) throw new Error('Keyboard Lock API is unavailable in this Chrome version/context.');
      await navigator.keyboard.lock(['MetaLeft','MetaRight','ControlLeft','ControlRight','AltLeft','AltRight','Escape']);
      locked=true; state.textContent='Keyboard capture requested. Host-reserved shortcuts may still be intercepted by the OS.';
    } catch(e) { state.textContent='Keyboard capture unavailable: '+e.message; }
  });
  window.addEventListener('keydown', e => { if (escapeCombo(e)) { e.preventDefault(); e.stopImmediatePropagation(); release(); } }, true);
  window.addEventListener('blur', () => { if (locked) { try { navigator.keyboard.unlock(); } catch {} locked=false; } });
  document.addEventListener('fullscreenchange', () => { if (!document.fullscreenElement && locked) { try { navigator.keyboard.unlock(); } catch {} locked=false; } });
})();