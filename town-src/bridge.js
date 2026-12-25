/* When a game is opened from Gus's City: no second start screen, one way home that is always in reach, and the city hears when a round is finished */
(() => {
  let C = null; try { C = parent !== window && parent.CITY; } catch (e) {} if (!C) return;
  const acs = []; for (const k of ['AudioContext', 'webkitAudioContext']) { const A = window[k]; if (A) window[k] = class extends A { constructor(...a) { super(...a); acs.push(this); } }; }
  const wake = () => acs.forEach(a => { if (a.state !== 'running') a.resume().catch(() => {}); }); for (const e of ['pointerdown', 'touchend', 'keydown']) addEventListener(e, wake, true);
  // in the city, clothes and keychains are bought in town: no choosers, prize machines or keychain prizes inside a game
  const GG = () => { const w = window.XG || window.SG || window.FG || window.VG || window.PG || window.TG || window.RG || window.HG || window.KG || window.QG; return w && w.G; };
  addEventListener('storage', e => { const g = GG(); if (!g || e.newValue === null) return; try { if (e.key === 'gus-cross-coins') g.coins = +e.newValue || 0; if (e.key === 'gus-cross-owned') g.owned = JSON.parse(e.newValue); if (e.key === 'gus-cross-fit') g.fit = e.newValue; } catch (er) {} });      // bought something in another tab
  const keep = () => { const g = GG(), k = window.RG ? 'gus-run-best' : window.PG ? 'gus-drop-best' : 0; if (!g || !k) return; try { const v = Math.floor(Math.max(g.best || 0, window.PG ? g.score || 0 : 0)); if (v > (+localStorage.getItem(k) || 0)) localStorage.setItem(k, v); } catch (e) {} }; addEventListener('pagehide', keep);      // leaving halfway keeps a new best
  window.CITY_GAME = 1; const css = document.createElement('style'); css.textContent = '[id$=WardB],[id$=SpinB],[id$=FitName],#sPrev,#sNext,#xPrev,#xNext,#fPrev,#fNext,#vPrev,#vNext,#pPrev,#pNext,#tPrev,#tNext,#rPrev,#rNext,#hPrev,#hNext,#kPrev,#kNext,.keysBtn,#bKeys,#bExp,#keyDrop,#pLad{display:none!important}[id$=Post] img{max-height:180px;width:auto!important}#menu,.backTop,.modeBtn,a[id$=Home],#sAll,.hgames{display:none!important}[id$=Snd],#snd{min-height:44px}#xScore small:not(.nx){display:table;margin:2px auto 0;background:#161b2b;border-radius:9px;padding:1px 8px}'; document.head.appendChild(css);
  const quiet = e => e.stopPropagation(), INK = '#161b2b';
  const exit = (txt, css) => { const b = document.createElement('button'); b.type = 'button'; b.textContent = txt; b.style.cssText = css; for (const e of ['pointerdown', 'touchstart', 'mousedown']) b.addEventListener(e, quiet, { passive: true }); b.addEventListener('click', e => { e.stopPropagation(); keep(); C.leave(); }); return b; };
  const PILL = `font:700 14px "Instrument Sans",system-ui,sans-serif;background:#f6efe0;color:${INK};border:3px solid ${INK};border-radius:999px;box-shadow:0 3px 0 ${INK};min-height:44px;padding:0 13px;`, BIG = `font:800 17px "Bricolage Grotesque",sans-serif;background:#fff;color:${INK};border:3px solid ${INK};border-radius:14px;box-shadow:0 4px 0 ${INK};padding:10px 16px;min-height:46px;`;
  function boot() {
    try { KEYS.check = () => []; KEYS.drop = () => {}; KEYS.arcade = () => { const st = store(), pd = st.playDays || (st.playDays = {}), d = seedOf(new Date()); if (!pd[d]) { pd[d] = 1; persist(); } return []; }; } catch (e) {}
    const root = window.ARCADE_PAGE && document.querySelector('#hRoot,#kRoot,#qRoot,#xRoot,#sRoot,#fRoot,#pRoot,#rRoot,#vRoot,#tRoot');
    if (root) {
      // still tapping when the round ends? the end card ignores touches until the thumb has rested for half a second
      let until = 0; const hold = () => { until = performance.now() + 550; }; for (const ev of ['pointerdown', 'click', 'touchstart']) addEventListener(ev, e => { if (performance.now() < until && e.target.closest && e.target.closest('button')) { e.preventDefault(); e.stopImmediatePropagation(); } if (ev === 'pointerdown' && until && performance.now() < until) hold(); }, { capture: true, passive: false });
      root.appendChild(exit('\u2039 Town', PILL + 'position:absolute;left:10px;top:max(8px,env(safe-area-inset-top));z-index:6'));
      const look = () => { const again = root.querySelector('[id$=Again],#sFree'); if (!again || root.querySelector('.cityBack')) return; C.finished(); let n = 0; try { n = +localStorage.getItem('gus-cross-coins') || 0; } catch (e) {} const b = exit(n > 5 ? 'Spend ' + n + ' slices in town' : 'Back to town', BIG.replace('#fff', '#f2c94c')); const old = [...root.querySelectorAll('p')].find(e => /to spend in town/.test(e.textContent)); if (old) old.remove(); again.style.background = '#fff'; hold(); const row = document.createElement('div'); b.className = 'cityBack'; row.className = 'row'; row.appendChild(b); again.closest('.row').after(row);
        if (C.quick) { b.textContent = 'Into town \u203A'; const t = setTimeout(() => { if (b.isConnected) { keep(); C.leave(); } }, 5000); root.addEventListener('click', e => { if (e.target.closest && e.target.closest('button') && e.target.closest('button') !== b) clearTimeout(t); }, true); } };      // came in through Play now: the town follows by itself
      new MutationObserver(look).observe(root, { childList: true, subtree: true });
    } else {
      const s = document.getElementById('snd'); s.after(exit('\u2039 Town', s.style.cssText)); s.nextSibling.className = 'pill';
      // the puzzles used to lead on to the old arcade menu; from the town every one of those doors comes back to the town
      const OUT = ['dash', 'home', 'modes', 'bhome', 'chome', 'bdays', 'cities', 'archive', 'stats', 'keys', 'secrets', 'explore', location.hash === '#city' ? 'ranked' : 'crowd'], shut = () => { for (const id of ['b1', 'b2', 'b3']) { const x = document.getElementById(id); if (x && !x.hidden && OUT.includes(x.dataset.act)) x.hidden = true; } if (typeof API === 'undefined') { const bd = document.getElementById('board'); if (bd && !bd.hidden) bd.hidden = true; } };
      try { HOMEPG.show = HOMEPG.cityHome = () => { const t = location.hash !== '#city' && todayRun(); if (t && t.done) { G.showResult = true; card('today'); } else C.leave(); }; const t = todayRun(); if (location.hash === '#today' && t && t.done) { $('card').classList.remove('arcadeLook', 'hasBack'); HOMEPG.show(); } } catch (e) {}
      new MutationObserver(shut).observe(document.getElementById('card'), { childList: true, subtree: true, attributes: true, attributeFilter: ['hidden', 'data-act'] }); shut();
      const b = exit('\u2039 Back to town', 'width:100%;margin-top:10px;' + BIG); b.style.background = '#f2c94c'; const tm = document.getElementById('tomorrow'); if (tm) tm.before(b); else document.getElementById('card').appendChild(b);
      const intro = () => { const g = document.getElementById('ciGo'); if (g && !g.dataset.c) { g.dataset.c = 1; g.after(exit('\u2039 Back to town', 'display:block;margin:10px auto 0;border:0;background:none;text-decoration:underline;min-height:44px;font:700 15px "Instrument Sans",sans-serif;color:' + INK)); } }; new MutationObserver(intro).observe(document.body, { childList: true, subtree: true }); intro();
      setInterval(() => { try { if (G.run && (G.run.done || G.run.cur > 0)) C.finished(G.run.cur >= 5 && (G.run.ranked || G.run.crowdDay === todaySeed())); } catch (e) {} }, 700);      // one thing found counts as a proper go
    }
    window.CITY_START = sound => {
      if (!root) { const s = document.getElementById('snd'); if (s && (s.getAttribute('aria-pressed') === 'true') !== !!sound) s.click(); return; }
      if (!sound) { const s = root.querySelector('[id$=Snd]'); if (s) s.click(); }
      if (location.hash === '#daily') return;                         // three tries a day: that one waits for its own Start
      const p = root.querySelector('[id$=Play]'); if (p) p.click();
      let ran = 0; try { ran = localStorage.getItem('gus-city-ran'); localStorage.setItem('gus-city-ran', 1); } catch (e) {} const g = root.querySelector('#rGo'); if (g && ran) g.click();
    };
    requestAnimationFrame(() => requestAnimationFrame(() => C.ready(window)));
  }
  if (document.readyState === 'complete') boot(); else addEventListener('load', boot);
})();
