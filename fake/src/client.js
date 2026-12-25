/* ================= FAKE GUS: one of you is spotting, the rest are hiding as Gus ================= */
(() => {
  function boot() {
    for (const e of [...document.body.children]) if (e.id !== 'gRoot') e.style.display = 'none';
    try { calm = true; CUR_SANTA = false; } catch (e) {}
    const { Room, W, H, SPOTS, POOL, FITS } = FAKE, INK = '#161b2b', CREAM = '#f6efe0', GOLD = '#f2c94c', COL = ['#e2574c', '#3b7dd8', '#3f9a5f', '#8e5bc0', '#e8883a', '#1f9aa5', '#d6568f', '#7a5a3a'], TAU = 6.2832;
    const HEAD = '"Bricolage Grotesque",system-ui,sans-serif', BODY = '"Instrument Sans",system-ui,sans-serif', CALM = matchMedia('(prefers-reduced-motion: reduce)').matches, ONLINE = !!window.FAKE_ONLINE, TOWN = (() => { try { return parent !== window && parent.CITY ? parent.CITY : null; } catch (e) { return null; } })();      // opened from the fairground?
    const root = document.createElement('div'); root.id = 'gRoot';
    root.innerHTML = `<style>
      #gRoot{position:fixed;inset:0;background:${INK};font-family:${BODY};color:${INK};-webkit-user-select:none;user-select:none;-webkit-tap-highlight-color:transparent;overflow:hidden}
      #gRoot [hidden]{display:none!important}
      #gCv{position:absolute;inset:0;width:100%;height:100%;touch-action:none;display:block}
      #gTop{position:absolute;top:max(8px,env(safe-area-inset-top));left:8px;right:8px;display:flex;gap:6px;align-items:center;z-index:3;pointer-events:none}
      #gTop>*{pointer-events:auto;font:800 15px/1 ${HEAD};background:${CREAM};color:${INK};border:3px solid ${INK};border-radius:999px;min-height:44px;box-sizing:border-box;padding:0 13px;display:flex;align-items:center;text-decoration:none;white-space:nowrap}
      #gTime{font-size:19px!important;font-variant-numeric:tabular-nums}#gTime.low{background:#e2574c;color:#fff}#gPie{flex:1;justify-content:center}
      #gBar{position:absolute;left:8px;right:8px;bottom:max(8px,env(safe-area-inset-bottom));z-index:3;background:${CREAM};border:3px solid ${INK};border-radius:18px;padding:9px 12px;min-height:62px;box-sizing:border-box;display:flex;gap:10px;align-items:center;max-width:560px;margin:0 auto}
      #gBar b{font:800 17px/1.15 ${HEAD};display:block}#gBar small{font:600 14px/1.25 ${BODY};display:block}#gBar .tx{flex:1;min-width:0}
      #gBar button{font:800 17px/1 ${HEAD};border:3px solid ${INK};border-radius:13px;background:#e2574c;color:#fff;min-height:46px;padding:0 14px;box-shadow:0 3px 0 ${INK}}
      #gBar .er{display:flex;gap:6px;margin-top:4px;flex-wrap:wrap}#gBar .er span{font:700 14px/1 ${BODY};border:2px solid ${INK};border-radius:99px;padding:5px 9px;background:#fff}#gBar .er span.ok{background:#8fd6a6}
      #gToast{position:absolute;top:calc(max(8px,env(safe-area-inset-top)) + 54px);left:50%;transform:translateX(-50%);z-index:4;background:${INK};color:${CREAM};border:2px solid ${CREAM};font:700 16px/1.25 ${BODY};border-radius:14px;padding:9px 15px;text-align:center;max-width:86%;box-sizing:border-box;width:max-content}
      #gVeil{position:absolute;inset:0;background:rgba(16,20,34,.55);display:flex;padding:max(60px,calc(env(safe-area-inset-top) + 56px)) 14px 16px;overflow:auto;z-index:5;box-sizing:border-box}
      #gCard{background:${CREAM};border:4px solid ${INK};border-radius:22px;box-shadow:0 7px 0 ${INK};padding:18px;max-width:370px;width:100%;box-sizing:border-box;text-align:center;margin:auto}
      #gCard h1{font:800 40px/.95 ${HEAD};margin:2px 0 8px;letter-spacing:-.02em}#gCard h2{font:800 27px/1.05 ${HEAD};margin:2px 0 8px}#gCard p{font-size:16px;line-height:1.35;margin:8px 0}
      #gCard button{font:800 18px/1.1 ${HEAD};border:3px solid ${INK};border-radius:14px;padding:11px 16px;min-height:50px;background:#fff;color:${INK};box-shadow:0 4px 0 ${INK};width:100%;margin-top:11px}#gCard button.go{background:${GOLD};font-size:21px;min-height:56px}#gCard button:disabled{opacity:.5}#gCard button.link{border:0;box-shadow:none;background:none;text-decoration:underline;font:700 16px ${BODY};min-height:44px;margin-top:4px}
      #gCard label{display:block;text-align:left;font:700 14px ${BODY};margin:12px 0 4px}#gCard input{width:100%;box-sizing:border-box;font:700 18px ${BODY};border:3px solid ${INK};border-radius:12px;padding:10px 12px;background:#fff;color:${INK};-webkit-user-select:text;user-select:text}
      #gCard .code{font:800 50px/1 ${HEAD};letter-spacing:.12em;padding-left:.12em;margin:2px 0}
      #gCard ul{list-style:none;margin:10px 0 0;padding:0;text-align:left}#gCard li{display:flex;align-items:center;gap:9px;font:700 17px/1.2 ${BODY};padding:8px 2px;border-top:2px solid rgba(22,27,43,.13)}#gCard li i{width:15px;height:15px;border-radius:9px;border:2px solid ${INK};flex:none}#gCard li span{flex:1;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}#gCard li em{font-style:normal;font-weight:600;font-size:14px;opacity:.8}#gCard li b{font:800 19px ${HEAD}}
      #gCard .how{display:grid;grid-template-columns:auto 1fr;gap:9px 11px;text-align:left;margin:13px 0 4px;align-items:start;font-size:15.5px;line-height:1.3}#gCard .how strong{font:800 14px/26px ${HEAD};width:26px;height:26px;border-radius:99px;background:${INK};color:${CREAM};text-align:center}
      #gCard .sp{font:800 20px/1.3 ${HEAD}}#gCard canvas{display:block;margin:0 auto 4px}
      #gTurn{display:none;position:absolute;inset:0;z-index:9;background:${INK};color:${CREAM};flex-direction:column;align-items:center;justify-content:center;gap:8px;text-align:center;font:600 17px ${BODY}}#gTurn b{font:800 30px ${HEAD}}
      @media(max-height:480px) and (orientation:landscape) and (pointer:coarse){#gTurn{display:flex}}
      @media(max-height:480px){#gVeil{padding-top:10px}#gCard{max-width:520px;padding:12px 16px}}
      </style><canvas id="gCv" role="img" aria-label="A busy square full of men who all look like Gus"></canvas><div id="gTop"><a id="gHome" href="/games">\u2039<span class="hm">\u00a0Games</span></a><div id="gTime" hidden></div><div id="gPie" hidden></div><button id="gSnd" aria-label="Sound" style="margin-left:auto">\u266a</button></div><div id="gToast" role="status" hidden></div><div id="gBar" hidden></div><div id="gVeil"><div id="gCard"></div></div><div id="gTurn"><b>Turn your phone upright</b><span>Fake Gus needs a tall screen.</span></div>`;
    document.body.appendChild(root); const $g = id => document.getElementById(id), cv = $g('gCv'), c = cv.getContext('2d');
    const LS = (k, v) => { try { if (v === undefined) return localStorage.getItem(k); localStorage.setItem(k, v); } catch (e) { return null; } };
    const tell = n => { if (ONLINE) try { ping(n); } catch (e) {} };
    const homeTo = () => { const b = $g('gHome'); b.hidden = !ONLINE && !TOWN; if (TOWN) b.querySelector('.hm').textContent = G.rd && cw < 520 ? '' : '\u00a0Town'; else if (G.rd && cw < 520) b.hidden = true; }, out = () => { hang(); TOWN.leave(); };
    if (TOWN) { $g('gHome').setAttribute('aria-label', 'Back to town'); $g('gHome').addEventListener('click', e => { e.preventDefault(); out(); }); window.CITY_START = s => { if (!s) { on = false; snd(); } }; }
    if (ONLINE) (async () => { try { await API.init(); ping('seen'); } catch (e) {} })();      // so games and visits are counted

    /* ---------- the view: the whole square on one screen, no camera ---------- */
    let cw = 0, ch = 0, DPR = 1, Z = 1, ox = 0, oy = 0, BG = null;
    function size() { DPR = Math.min(2, devicePixelRatio || 1); cw = innerWidth; ch = innerHeight; cv.width = cw * DPR; cv.height = ch * DPR; const top = 56, bot = 76, h = Math.max(200, ch - top - bot); Z = Math.min(cw / W, h / H); ox = (cw - W * Z) / 2; oy = top + (h - H * Z) / 2; BG = null; SPR.clear(); }
    const world = (x, y) => [(x - ox) / Z, (y - oy) / Z];

    /* ---------- drawing ---------- */
    const bx = (g, x, y, w, h, f, r, lw) => { g.fillStyle = f; g.strokeStyle = INK; g.lineWidth = lw || 2; g.beginPath(); g.roundRect(x, y, w, h, r === undefined ? 3 : r); g.fill(); g.stroke(); };
    const el = (g, x, y, a, b, f, lw) => { g.fillStyle = f; g.beginPath(); g.ellipse(x, y, a, b, 0, 0, TAU); g.fill(); if (lw !== 0) { g.strokeStyle = INK; g.lineWidth = lw || 2; g.stroke(); } };
    const pl = (g, p, f, lw) => { g.fillStyle = f; g.strokeStyle = INK; g.lineWidth = lw || 2; g.lineJoin = 'round'; g.beginPath(); p.forEach((q, i) => i ? g.lineTo(q[0], q[1]) : g.moveTo(q[0], q[1])); g.closePath(); g.fill(); g.stroke(); };
    const tx = (g, s, x, y, px, f) => { g.fillStyle = f || INK; g.font = `800 ${px}px ${HEAD}`; g.textAlign = 'center'; g.textBaseline = 'middle'; g.fillText(s, x, y); };
    const sh = (g, x, y, a) => el(g, x, y, a, a * 0.24, 'rgba(22,27,43,.2)', 0);
    const slice = (g, x, y, k) => { g.save(); g.translate(x, y); g.scale(k, k); pl(g, [[-9, -7], [9, -7], [0, 11]], '#f7c548', 1.8); bx(g, -10.5, -10.5, 21, 5.5, '#c98a45', 3, 1.8); el(g, -3, -1.5, 2.1, 2.1, '#d8412f', 0); el(g, 3, 0.5, 2.1, 2.1, '#d8412f', 0); g.restore(); };
    const awn = (g, x, y, w, a, b) => { const n = 5; for (let i = 0; i < n; i++) { g.fillStyle = i % 2 ? b : a; g.strokeStyle = INK; g.lineWidth = 1.8; g.beginPath(); g.moveTo(x + w / n * i, y); g.lineTo(x + w / n * (i + 1), y); g.lineTo(x + w / n * (i + 1), y + 11); g.arc(x + w / n * (i + 0.5), y + 11, w / n / 2, 0, Math.PI); g.closePath(); g.fill(); g.stroke(); } };
    // each thing stands just behind its spot, so its feet are at y - 16
    const THING = [
      (g, x, y) => { sh(g, x, y, 34); bx(g, x - 29, y - 32, 58, 27, '#d8412f'); tx(g, 'PIZZA', x, y - 18, 13, '#fff'); el(g, x - 18, y - 3, 6, 6, '#8b93a3'); el(g, x + 18, y - 3, 6, 6, '#8b93a3'); bx(g, x - 25, y - 56, 3, 24, '#8b93a3', 0, 1.4); bx(g, x + 22, y - 56, 3, 24, '#8b93a3', 0, 1.4); awn(g, x - 32, y - 66, 64, '#fff', '#d8412f'); },
      (g, x, y) => { sh(g, x, y, 36); bx(g, x - 31, y - 46, 62, 46, '#2f6f73'); bx(g, x - 25, y - 34, 50, 18, '#1d3f45'); [['#f2c94c', -20], ['#e2574c', -8], ['#8fb9d8', 4], ['#f6efe0', 15]].forEach(([k, d]) => bx(g, x + d - 3, y - 31, 9, 12, k, 1, 1.2)); awn(g, x - 34, y - 55, 68, '#f2c94c', '#fff'); tx(g, 'NEWS', x, y - 8, 11, CREAM); },
      (g, x, y) => { sh(g, x, y, 20); bx(g, x - 2.5, y - 66, 5, 66, '#8b93a3', 0); bx(g, x - 23, y - 84, 46, 33, '#fff'); g.strokeStyle = '#d8412f'; g.lineWidth = 2.4; g.strokeRect(x - 9, y - 72, 18, 13); el(g, x, y - 53, 10, 3, 'rgba(0,0,0,0)', 2.6); g.strokeStyle = '#d8412f'; g.stroke(); g.strokeStyle = CREAM; g.lineWidth = 1.2; g.beginPath(); for (const d of [-8, -3, 3, 8]) { g.moveTo(x + d, y - 51); g.lineTo(x + d * 0.6, y - 39); } g.stroke(); },
      (g, x, y) => { sh(g, x, y, 34); for (const d of [-24, 21]) bx(g, x + d, y - 15, 4, 15, '#3c4457', 1, 1.6); bx(g, x - 31, y - 33, 62, 6, '#b0733e', 2); bx(g, x - 31, y - 25, 62, 6, '#b0733e', 2); bx(g, x - 33, y - 16, 66, 6, '#c98a45', 2); },
      (g, x, y) => { sh(g, x, y, 19); bx(g, x - 16, y - 70, 32, 70, '#c8352c', 4); bx(g, x - 11, y - 55, 22, 42, '#bfe0ea', 2); g.strokeStyle = INK; g.lineWidth = 1.3; g.beginPath(); g.moveTo(x, y - 55); g.lineTo(x, y - 13); g.moveTo(x - 11, y - 41); g.lineTo(x + 11, y - 41); g.moveTo(x - 11, y - 27); g.lineTo(x + 11, y - 27); g.stroke(); tx(g, 'PHONE', x, y - 62.5, 8, '#fff'); },
      null,
      (g, x, y) => { sh(g, x, y, 40); bx(g, x - 37, y - 47, 74, 42, '#3f9a8f', 7); bx(g, x - 30, y - 41, 37, 17, '#fff3c9', 2); awn(g, x - 33, y - 46, 43, '#fff', '#3f9a8f'); bx(g, x + 14, y - 41, 17, 15, '#bfe0ea', 3); tx(g, 'COFFEE', x - 5, y - 13, 11, '#fff'); el(g, x - 21, y - 3, 7, 7, '#3c4457'); el(g, x + 21, y - 3, 7, 7, '#3c4457'); },
      (g, x, y) => { sh(g, x, y, 16); bx(g, x - 10, y - 9, 4, 9, '#1f3f7a', 0); bx(g, x + 6, y - 9, 4, 9, '#1f3f7a', 0); g.fillStyle = '#3b7dd8'; g.strokeStyle = INK; g.lineWidth = 2; g.beginPath(); g.moveTo(x - 14, y - 6); g.lineTo(x - 14, y - 34); g.arc(x, y - 34, 14, Math.PI, 0); g.lineTo(x + 14, y - 6); g.closePath(); g.fill(); g.stroke(); bx(g, x - 9, y - 36, 18, 4, '#17315f', 1, 1.2); tx(g, 'MAIL', x, y - 20, 9, '#fff'); },
      (g, x, y) => { sh(g, x, y, 30); bx(g, x - 5, y - 24, 10, 24, '#8a5a34', 1); el(g, x - 16, y - 40, 17, 16, '#3f8f55'); el(g, x + 16, y - 40, 17, 16, '#3f8f55'); el(g, x, y - 58, 21, 20, '#4ea566'); el(g, x, y - 38, 18, 13, '#4ea566', 0); },
    ];
    function ground(g) {
      g.fillStyle = '#26314f'; g.fillRect(-900, -900, 2600, 2600); g.fillStyle = '#d9cbb0'; g.fillRect(-900, 58, 2600, 1600);
      const cols = ['#e0a55b', '#c86f5a', '#7fa9b8', '#d9b777', '#8fa77c', '#b98aa0'];
      for (let i = -9, x = -640; x < 1100; i++) { const w = 74 + (i * 37 % 23 + 23) % 23, k = cols[((i % 6) + 6) % 6]; bx(g, x, -70, w, 130, k, 0); for (let u = 0; u < 3; u++) bx(g, x + 9 + u * (w - 18) / 3, -8 + (i & 1) * 3, 13, 20, (i + u) % 3 ? '#fff0b8' : '#3c4a6b', 1, 1.5); bx(g, x + 6, 28, w - 12, 9, ['#d8412f', '#2f6f73', '#3b7dd8'][((i % 3) + 3) % 3], 1, 1.5); bx(g, x + 10, 37, w - 20, 22, '#fff0b8', 0, 1.5); x += w; }
      g.strokeStyle = 'rgba(120,96,60,.2)'; g.lineWidth = 1.4; g.beginPath(); for (let y = 58, r = 0; y < 900; y += 26, r++) { g.moveTo(-900, y); g.lineTo(1700, y); for (let x = -900 + (r % 2) * 27; x < 1700; x += 54) { g.moveTo(x, y); g.lineTo(x, y + 26); } } g.stroke(); g.fillStyle = 'rgba(22,27,43,.14)'; g.fillRect(-900, 58, 2600, 7);
      el(g, POOL.x, POOL.y + 4, 92, 56, '#cbb993', 0);
      el(g, POOL.x, POOL.y + 6, POOL.a, POOL.b, '#8f97a8'); el(g, POOL.x, POOL.y, POOL.a, POOL.b, '#c6ccd6'); el(g, POOL.x, POOL.y, POOL.a - 8, POOL.b - 6, '#6fb7d6');
    }
    const fountain = (g, t) => { const x = POOL.x, y = POOL.y; g.strokeStyle = 'rgba(255,255,255,.7)'; g.lineWidth = 1.6; for (let i = 0; i < 2; i++) { const k = CALM ? 0.5 : (t * 0.5 + i * 0.5) % 1; g.globalAlpha = 1 - k; g.beginPath(); g.ellipse(x, y, 12 + k * 34, 6 + k * 16, 0, 0, TAU); g.stroke(); } g.globalAlpha = 1; bx(g, x - 5, y - 34, 10, 36, '#c6ccd6', 2); el(g, x, y - 34, 19, 6, '#c6ccd6'); el(g, x, y - 35, 14, 3.6, '#6fb7d6', 0); g.strokeStyle = '#d9f1fa'; g.lineWidth = 2.6; g.lineCap = 'round'; for (const d of [-1, 1]) { g.beginPath(); g.moveTo(x, y - 48); g.quadraticCurveTo(x + d * 14, y - 58, x + d * 20, y - 32); g.stroke(); } g.lineCap = 'butt'; };
    const SPR = new Map(), GK = 0.62;
    function sprite(fit) { let s = SPR.get(fit); if (s) return s; const k = Z * DPR, w = 48, h = 62; s = document.createElement('canvas'); s.width = Math.ceil(w * k); s.height = Math.ceil(h * k); const g = s.getContext('2d'); g.setTransform(k, 0, 0, k, 0, 0); g.translate(w / 2, h - 5); g.scale(GK, GK); gus(g, 0, 0, 'stand', { fit }); s.w = w; s.h = h; SPR.set(fit, s); return s; }
    function drawGus(q, t, fit) { const s = sprite(fit), go = q.go && !CALM, ph = q.walk * 0.32; el(c, q.x, q.y, 12, 3.4, 'rgba(22,27,43,.24)', 0); c.save(); c.translate(q.x, q.y - (go ? Math.abs(Math.sin(ph)) * 2.4 : 0)); if (go) c.rotate(Math.sin(ph) * 0.07); if (q.flip) c.scale(-1, 1); if (q.dim) c.globalAlpha = 0.45; c.drawImage(s, -s.w / 2, -s.h + 5, s.w, s.h); c.restore(); }
    const tag = (s, x, y, f, k) => { c.font = `800 13px ${HEAD}`; const w = c.measureText(s).width + 14; x = Math.max(w / 2 + 3, Math.min(W - w / 2 - 3, x)); bx(c, x - w / 2, y - 11, w, 21, f, 10, 2); tx(c, s, x, y, 13, k || '#fff'); };

    /* ---------- sound ---------- */
    let AC = null, on = LS('gus-fake-snd') !== '0'; const snd = () => { $g('gSnd').textContent = on ? '\u266a' : '\u266a\u0336'; $g('gSnd').setAttribute('aria-pressed', on); $g('gSnd').style.opacity = on ? 1 : 0.55; }; snd();
    const wake = () => { if (!on) return; try { AC = AC || new (window.AudioContext || window.webkitAudioContext)(); if (AC.state !== 'running') AC.resume(); } catch (e) {} };
    for (const e of ['touchend', 'pointerup', 'click', 'keydown']) root.addEventListener(e, wake, true);
    const tone = (a, b, d, w, v, at) => { if (!on || !AC) return; try { const o = AC.createOscillator(), g = AC.createGain(), t = AC.currentTime + (at || 0); o.type = w || 'sine'; o.frequency.setValueAtTime(a, t); o.frequency.exponentialRampToValueAtTime(Math.max(30, b), t + d); g.gain.setValueAtTime(0.0001, t); g.gain.exponentialRampToValueAtTime(v || 0.12, t + 0.012); g.gain.exponentialRampToValueAtTime(0.0001, t + d); o.connect(g); g.connect(AC.destination); o.start(t); o.stop(t + d + 0.03); } catch (e) {} };
    const FX = { ding: () => { tone(880, 880, 0.16, 'triangle', 0.15); tone(1320, 1320, 0.3, 'triangle', 0.13, 0.09); }, hit: () => { tone(300, 620, 0.16, 'square', 0.07); tone(620, 940, 0.3, 'square', 0.07, 0.15); }, miss: () => { tone(240, 120, 0.35, 'sawtooth', 0.08); }, go: () => { tone(520, 780, 0.2, 'triangle', 0.13); }, end: () => { tone(523, 523, 0.14, 'triangle', 0.12); tone(659, 659, 0.14, 'triangle', 0.12, 0.13); tone(784, 784, 0.34, 'triangle', 0.12, 0.26); }, tick: () => tone(700, 700, 0.05, 'square', 0.03) };
    $g('gSnd').onclick = () => { on = !on; LS('gus-fake-snd', on ? '1' : '0'); snd(); };

    /* ---------- state from the room ---------- */
    const G = { room: null, rd: null, g: [], sel: -1, out: {}, reveal: null, final: null, mode: '', t: 0, dest: null }, name = id => { const p = G.room && G.room.players.find(q => q.id === id); return p ? p.name : 'Someone'; }, colOf = id => COL[Math.max(0, G.room ? G.room.players.findIndex(p => p.id === id) : 0) % COL.length], you = () => G.room ? G.room.you : 0, isHost = () => G.room && G.room.host === G.room.you;
    let toastT = 0; const say = (s, ms) => { const e = $g('gToast'); e.textContent = s; e.hidden = false; clearTimeout(toastT); toastT = setTimeout(() => { e.hidden = true; }, ms || 2600); };
    const esc = s => String(s).replace(/[&<>"]/g, k => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' })[k]);
    const card = h => { $g('gCard').innerHTML = h; $g('gVeil').hidden = false; $g('gVeil').scrollTop = 0; }, shut = () => { $g('gVeil').hidden = true; };
    const plural = (n, a) => n + ' ' + a + (n === 1 ? '' : 's');

    let net = null;                                                    // whichever room we are talking to: a real one, or the one in this page
    function solo() { hang(); G.mode = 'solo'; const r = new Room('', (id, m) => { if (id === me.id) hear(JSON.parse(JSON.stringify(m))); }, { practice: 1 }); const me = r.add((LS('gus-fake-name') || 'You').slice(0, 12)); for (const n of ['Walt', 'Pip', 'June']) r.add(n, 1); net = { send: m => r.msg(me.id, m), step: dt => r.step(dt), close() {}, r }; r.enter(me); r.start(); tell('fake'); }
    let ws = null, want = null, tries = 0, retry = 0;
    const key = (() => { let k = null; try { k = sessionStorage.getItem('gus-fake-key'); } catch (e) {} if (!/^[a-z0-9]{12,40}$/.test(k || '')) { k = Array.from(crypto.getRandomValues(new Uint8Array(12)), b => b.toString(16).padStart(2, '0')).join(''); try { sessionStorage.setItem('gus-fake-key', k); } catch (e) {} } return k; })();
    function hang() { want = null; clearTimeout(retry); if (ws) { const w = ws; ws = null; try { w.close(); } catch (e) {} } net = null; Object.assign(G, { room: null, rd: null, g: [], sel: -1, out: {}, reveal: null, final: null, mode: '', dest: null }); $g('gBar').hidden = $g('gTime').hidden = $g('gPie').hidden = true; }
    function dial(code) {
      clearTimeout(retry); G.mode = 'live'; want = { code }; const w = ws = new WebSocket((location.protocol === 'https:' ? 'wss://' : 'ws://') + location.host + '/fake/ws'); let got = false;
      w.onopen = () => w.send(JSON.stringify({ k: 'join', room: want.code || undefined, name: LS('gus-fake-name') || 'Player', key }));
      w.onmessage = e => { if (w !== ws) return; const m = JSON.parse(e.data); if (m.k === 'no') { const why = m.why; hang(); return title({ gone: 'That game has ended or the code is wrong. Start a new one?', full: 'That game is full. Eight is the most.', busy: 'Too many games are running right now. Try again in a few minutes.', elsewhere: 'You opened this game in another tab.' }[why] || 'Could not join.'); } if (!got && m.k === 'room') { got = true; tries = 0; want.code = m.code; if (!TOWN) try { history.replaceState(null, '', '/fake?r=' + m.code); } catch (er) {} } hear(m); };
      w.onclose = () => { if (w !== ws) return; ws = null; if (!want) return; if (++tries > 12) { hang(); return title('The connection dropped. Check your signal and try again.'); } say('Reconnecting\u2026', 4000); const cd = want.code; retry = setTimeout(() => { if (want && !ws) dial(cd); }, Math.min(4000, 300 * tries * tries)); };
      net = { send: m => { if (ws && ws.readyState === 1) ws.send(JSON.stringify(m)); }, step() {}, close: hang };
    }
    document.addEventListener('visibilitychange', () => { if (!document.hidden && want && G.mode === 'live' && (!ws || ws.readyState > 1)) { tries = 0; dial(want.code); } });

    function hear(m) {
      if (m.k === 'room') { const was = G.room; G.room = m; if (m.phase === 'lobby') { G.rd = null; G.g = []; lobby(); } else if (was && was.phase === 'lobby' && G.mode === 'live') tell('fake'); if (m.phase === 'final' && G.final) finale(); }
      else if (m.k === 'round') { const fresh = !G.rd || G.rd.round !== m.round; G.rd = m; if (fresh) { G.g = []; G.out = {}; G.sel = -1; G.reveal = null; G.dest = null; } G.final = null; $g('gTime').hidden = $g('gPie').hidden = false; homeTo(); if (m.phase === 'ready') brief(); else shut(); bar(); pie(); }
      else if (m.k === 'play') { if (G.rd) G.rd.phase = 'play'; shut(); FX.go(); bar(); if (G.rd && G.rd.role === 'spot') say('Find the real players!'); if (G.rd && G.rd.role === 'hide') say('You\u2019re the one with the red arrow. Blend in.', 3400); }
      else if (m.k === 's') snap(m);
      else if (m.k === 'ding') { if (G.rd) G.rd.dings = m.n; pie(); FX.ding(); G.flash = G.t; if (G.rd && G.rd.role === 'spot') say('A slice just went! Who was standing still?', 1900); }
      else if (m.k === 'got') { if (G.rd) G.rd.got = m.got; bar(); if (m.got.length === 3) say('All three! Now don\u2019t get caught.'); }
      else if (m.k === 'out') { G.out[m.g] = { hit: m.hit, who: m.who, t: m.quiet ? -9 : G.t }; if (G.rd) G.rd.shots = m.left; if (G.sel === m.g) G.sel = -1; if (!m.quiet) { if (m.hit) { FX.hit(); say(m.who === you() ? 'You\u2019ve been spotted!' : name(m.who) + ' has been spotted!'); try { navigator.vibrate(60); } catch (e) {} } else { FX.miss(); say('Wrong one. That\u2019s just Gus.'); } } bar(); }
      else if (m.k === 'reveal') { G.reveal = m; G.revealT = G.t; if (G.rd) G.rd.phase = 'reveal'; G.sel = -1; FX.end(); shut(); $g('gToast').hidden = true; bar(); }
      else if (m.k === 'final') { G.final = m; prize(m); finale(); }
    }
    function snap(m) { const n = m.a.length / 3, first = G.g.length !== n; if (first) G.g = []; if (G.rd) G.rd.left = m.l; for (let i = 0; i < n; i++) { const x = m.a[i * 3] / 2, y = m.a[i * 3 + 1] / 2, f = m.a[i * 3 + 2]; let q = G.g[i]; if (!q) q = G.g[i] = { x, y, walk: i * 3 }; q.px = q.x; q.py = q.y; q.nx = x; q.ny = y; q.k = 0; q.go = f & 1; q.flip = !!(f & 2); } clock(); }
    let lastSec = -1; function clock() { if (!G.rd) return; const s = Math.ceil(G.rd.left), e = $g('gTime'); if (s === lastSec) return; lastSec = s; e.textContent = G.rd.phase === 'ready' ? 'Ready' : Math.floor(s / 60) + ':' + String(s % 60).padStart(2, '0'); e.classList.toggle('low', G.rd.phase === 'play' && s <= 10); if (G.rd.phase === 'play' && s <= 5 && s > 0) FX.tick(); }
    const pie = () => { if (G.rd) $g('gPie').textContent = '\u{1F355} ' + G.rd.dings + ' of ' + G.rd.need + ' taken'; };

    /* ---------- screens ---------- */
    const face = () => { const k = document.createElement('canvas'); k.width = 480; k.height = 168; k.style.width = '240px'; k.setAttribute('aria-hidden', 'true'); const g = k.getContext('2d'); g.scale(2, 2); [40, 93, 147, 200].forEach((x, i) => { g.save(); g.translate(x, 81); g.scale(0.95, 0.95); try { gus(g, 0, 0, 'stand', { fit: 'everyday', flip: i > 1 }); } catch (e) {} g.restore(); }); g.fillStyle = '#e2574c'; g.strokeStyle = INK; g.lineWidth = 2; g.beginPath(); g.arc(166, 14, 11, 0, TAU); g.fill(); g.stroke(); tx(g, '?', 166, 15, 16, '#fff'); return k; };
    const HOW = `<div class="how"><strong>1</strong><span>The square is full of Gus. Most are the computer. <b>Some are your friends.</b></span><strong>2</strong><span><b>Hiding:</b> tap where Gus should walk and take 3 pizza slices without standing out.</span><strong>3</strong><span><b>Spotting:</b> watch who moves like a person, then point him out.</span></div>`;
    const invited = () => { const q = /[?&]r=([a-z]{4})\b/i.exec(location.search); return ONLINE && q ? q[1].toUpperCase() : ''; };
    function title(note) {
      const inv = note ? '' : invited(), nm = LS('gus-fake-name') || '';
      card(`<h1>Fake Gus</h1>${note ? `<p role="alert"><b>${esc(note)}</b></p>` : inv ? `<p><b>You\u2019re invited to game ${inv}.</b></p>` : ''}${HOW}${ONLINE ? `<label for="gName">Your name, so friends know you</label><input id="gName" maxlength="12" autocomplete="nickname" enterkeyhint="go" value="${esc(nm)}" placeholder="Name"><button class="go" id="gLive">${inv ? 'Join the game' : 'Play with friends'}</button><button id="gSolo">Practice against the computer</button>${inv ? '' : '<button class="link" id="gCode">I have a code</button>'}` : `<button class="go" id="gSolo">Practice against the computer</button><p style="font-size:14.5px">Playing with friends needs the website. It\u2019s switched off in this test copy.</p>`}`);
      $g('gCard').prepend(face()); $g('gSolo').onclick = () => { keep(); solo(); };
      const keep = () => { const e = $g('gName'); if (e) { const v = e.value.trim().slice(0, 12); if (v) LS('gus-fake-name', v); return v; } return 'x'; };
      if (ONLINE) { const go = cd => { if (!keep()) { $g('gName').focus(); $g('gName').placeholder = 'Type a name first'; return; } card('<h2>One moment\u2026</h2><p>Opening the square.</p>'); tries = 0; dial(cd || inv); }; $g('gLive').onclick = () => go(); $g('gName').onkeydown = e => { if (e.key === 'Enter') go(); }; if ($g('gCode')) $g('gCode').onclick = () => { const v = (prompt('Four-letter code') || '').trim().toUpperCase(); if (/^[A-Z]{4}$/.test(v)) go(v); }; }
    }
    async function invite() { const url = location.origin + '/fake?r=' + G.room.code, text = 'One of these men is me. Come and find me in Fake Gus.'; tell('fakeinvite'); if (navigator.share) { try { await navigator.share({ text, url }); return; } catch (e) { if (e && e.name === 'AbortError') return; } } try { await navigator.clipboard.writeText(text + ' ' + url); say('Link copied. Send it to a friend.'); } catch (e) { say('Your code is ' + G.room.code, 5000); } }
    const rows = (list, f) => '<ul>' + list.map(p => `<li><i style="background:${colOf(p.id)}"></i><span>${esc(p.name)}${p.id === you() && p.name !== 'You' ? ' <em>(you)</em>' : ''}</span>${f(p)}</li>`).join('') + '</ul>';
    function lobby() {
      const P = G.room.players, enough = P.length > 1; $g('gBar').hidden = $g('gTime').hidden = $g('gPie').hidden = true; homeTo();
      card(`<p style="margin:0"><b>Your game\u2019s code</b></p><div class="code">${G.room.code}</div><button id="gInv" class="${enough ? '' : 'go'}">Invite friends</button>${rows(P, p => p.id === G.room.host ? '<em>starts the game</em>' : '')}${isHost() ? `<button id="gStart" class="${enough ? 'go' : ''}" ${enough ? '' : 'disabled'}>${enough ? 'Start' : 'Waiting for a friend\u2026'}</button>` : `<p><b>Waiting for ${esc(name(G.room.host))} to start.</b></p>`}<p style="font-size:14.5px">2 to 8 can play. Best with 3 or more.</p>`);
      $g('gInv').onclick = invite; if ($g('gStart')) $g('gStart').onclick = () => net.send({ k: 'start' });
    }
    function brief() {
      const r = G.rd, spot = name(G.room.spotter), of = r.rounds > 1 ? `<p style="margin:0"><b>Round ${r.round} of ${r.rounds}</b></p>` : '';
      card(of + (r.role === 'spot' ? `<h2>You\u2019re the spotter</h2><p>${G.mode === 'solo' ? 'Walt, Pip and June are' : G.room.players.length === 2 ? 'Your friend is' : 'Your friends are'} hiding among the Guses. You\u2019ll hear a <b>ding</b> each time one takes a slice: look at who was standing still.</p><p>You get <b>${plural(r.shots, 'guess').replace('guesss', 'guesses')}</b>.</p>` : r.role === 'hide' ? `<h2>You\u2019re hiding</h2><p>${esc(spot)} is looking for you. Take a slice at each of these:</p><p class="sp">${r.list.map(i => SPOTS[i][0]).join(' \u00b7 ')}</p><p>Tap the spot, then <b>stand still for about 2 seconds</b>. Walk like the computer: stroll, stop, take your time.</p>` : `<h2>You\u2019re watching</h2><p>You\u2019ll be in the next round.</p>`));
    }
    function bar() {
      const b = $g('gBar'), r = G.rd; if (!r) { b.hidden = true; return; } b.hidden = false; const mine = G.out[r.me];
      if (r.phase === 'reveal' && G.reveal) { const v = G.reveal, n = v.who.filter(w => w[2]).length, my = (v.gain.find(q => q[0] === you()) || [0, 0])[1]; b.innerHTML = `<div class="tx"><b>${{ caught: 'Everyone was spotted!', away: 'The fakes got away!', shots: 'Out of guesses!', time: 'Time\u2019s up!', gone: 'The spotter left.' }[v.why]}</b><small>${n} of ${v.who.length} spotted. You got ${plural(my, 'point')}.</small></div>`; return; }
      if (r.role === 'spot') { const s = G.sel >= 0; b.innerHTML = `<div class="tx"><b>${s ? 'Is it him?' : 'Tap a Gus you suspect'}</b><small>${plural(r.shots, 'guess').replace('guesss', 'guesses')} left</small></div>${s ? '<button id="gAcc">That\u2019s him!</button>' : ''}`; if (s) $g('gAcc').onclick = () => { net.send({ k: 'spot', g: G.sel }); G.sel = -1; bar(); }; }
      else if (r.role === 'hide' && !mine) { const d = r.got.length >= 3; b.innerHTML = `<div class="tx"><b>${d ? 'All done. Stay hidden!' : 'Tap where Gus should walk'}</b><div class="er">${r.list.map(i => `<span class="${r.got.includes(i) ? 'ok' : ''}">${r.got.includes(i) ? '\u2713 ' : ''}${SPOTS[i][0]}</span>`).join('')}</div></div>`; }
      else b.innerHTML = `<div class="tx"><b>${mine ? 'You were spotted' : 'You\u2019re watching'}</b><small>Can ${esc(name(G.room.spotter))} find the rest?</small></div>`;
    }
    function prize(m) {                                                // slices for a finished game, up to 30 a day
      const p = m.table.find(q => q.id === you()); G.won = 0; if (!p) return; const d = new Date(), day = d.getFullYear() * 1e4 + (d.getMonth() + 1) * 100 + d.getDate(); let s = {}; try { s = JSON.parse(LS('gus-fake-day')) || {}; } catch (e) {} if (s.d !== day) s = { d: day, n: 0 };
      G.won = Math.max(0, Math.min(30 - s.n, G.mode === 'solo' ? Math.floor(p.score / 2) : Math.min(15, p.score))); s.n += G.won; LS('gus-fake-day', JSON.stringify(s)); LS('gus-cross-coins', (+LS('gus-cross-coins') || 0) + G.won);
    }
    function finale() {
      const T = G.final.table, top = T[0].score, win = T.filter(p => p.score === top), me = win.some(p => p.id === you()); $g('gBar').hidden = $g('gTime').hidden = $g('gPie').hidden = true; G.rd = null; homeTo(); if (TOWN) TOWN.finished();
      card(`<h2>${win.length > 1 ? 'It\u2019s a tie!' : me ? 'You win!' : esc(win[0].name) + ' wins!'}</h2>${rows(T, p => `<b>${p.score}</b>`)}${G.won ? `<p><b>+${plural(G.won, 'pizza slice')}</b> to spend in town</p>` : ''}${G.mode === 'solo' ? `<button class="go" id="gAg">Practice again</button>${ONLINE ? '<button id="gFr">Play with friends</button>' : ''}` : isHost() ? '<button class="go" id="gAg">Play again</button><button id="gLb">Back to the lobby</button>' : `<p><b>Waiting for ${esc(name(G.room.host))} to go again.</b></p>`}${TOWN ? '<button id="gTn">Back to town</button>' : ONLINE ? '<button class="link" id="gTn">Go to Gus\u2019s town</button>' : ''}`);
      if ($g('gAg')) $g('gAg').onclick = () => { if (G.mode === 'solo') solo(); else net.send({ k: 'start' }); }; if ($g('gLb')) $g('gLb').onclick = () => net.send({ k: 'lobby' }); if ($g('gFr')) $g('gFr').onclick = () => { hang(); title(); }; if ($g('gTn')) $g('gTn').onclick = () => { if (TOWN) out(); else location.href = '/'; };
    }

    /* ---------- fingers ---------- */
    cv.addEventListener('pointerdown', e => {
      const r = G.rd; if (!r || !net) return; const [x, y] = world(e.clientX, e.clientY);
      if (r.role === 'hide' && !G.out[r.me] && (r.phase === 'play' || r.phase === 'ready')) { net.send({ k: 'go', x: Math.round(x), y: Math.round(y) }); G.dest = { x: Math.max(20, Math.min(W - 20, x)), y: Math.max(98, Math.min(H - 22, y)), t: G.t }; }
      else if (r.role === 'spot' && r.phase === 'play') { let b = -1, bd = 34; G.g.forEach((q, i) => { if (G.out[i]) return; const d = Math.hypot((q.x - x) * 1.15, (q.y - 22 - y) * 0.8); if (d < bd) { bd = d; b = i; } }); G.sel = b === G.sel ? -1 : b; bar(); }
    });

    /* ---------- draw ---------- */
    function draw(t) {
      if (!BG) { BG = document.createElement('canvas'); BG.width = cv.width; BG.height = cv.height; const g = BG.getContext('2d'); g.setTransform(DPR * Z, 0, 0, DPR * Z, ox * DPR, oy * DPR); ground(g); }
      c.setTransform(1, 0, 0, 1, 0, 0); c.drawImage(BG, 0, 0); c.setTransform(DPR * Z, 0, 0, DPR * Z, ox * DPR, oy * DPR);
      const r = G.rd, hide = r && r.role === 'hide' && !G.out[r.me], L = []; SPOTS.forEach((s, i) => { if (THING[i]) L.push([s[2] - 17, () => THING[i](c, s[1], s[2] - 17)]); }); L.push([POOL.y + 8, () => fountain(c, t)]);
      if (hide && r.phase !== 'reveal') for (const i of r.list) if (!r.got.includes(i)) { const s = SPOTS[i]; c.strokeStyle = GOLD; c.lineWidth = 3; c.setLineDash([7, 5]); c.beginPath(); c.ellipse(s[1], s[2], 32, 17, 0, 0, TAU); c.stroke(); c.setLineDash([]); }
      if (hide && G.dest && G.t - G.dest.t < 0.7) { c.globalAlpha = 1 - (G.t - G.dest.t) / 0.7; c.strokeStyle = '#fff'; c.lineWidth = 2.5; c.beginPath(); c.ellipse(G.dest.x, G.dest.y, 8 + (G.t - G.dest.t) * 14, 4 + (G.t - G.dest.t) * 7, 0, 0, TAU); c.stroke(); c.globalAlpha = 1; }
      const fit = r ? FITS[r.fit] : 'everyday', shown = G.reveal && r && r.phase === 'reveal';
      G.g.forEach((q, i) => { const o = G.out[i], real = shown && G.reveal.who.find(w => w[0] === i); q.dim = shown ? !real : false; L.push([q.y, () => { if (i === G.sel) { c.strokeStyle = '#e2574c'; c.lineWidth = 3.5; c.beginPath(); c.ellipse(q.x, q.y, 19, 8, 0, 0, TAU); c.stroke(); } drawGus(q, t, fit); }]); });
      L.sort((a, b) => a[0] - b[0]); for (const q of L) q[1]();
      if (hide && r.phase !== 'reveal') for (const i of r.list) if (!r.got.includes(i)) slice(c, SPOTS[i][1] + (i === 5 ? 0 : 25), SPOTS[i][2] - (i === 5 ? 22 : 34) + (CALM ? 0 : Math.sin(t * 3 + i) * 2), 0.95);
      G.g.forEach((q, i) => { const o = G.out[i], real = shown && G.reveal.who.find(w => w[0] === i), hop = CALM ? 0 : Math.abs(Math.sin(t * 4)) * 3;
        if (real) { tag(name(real[1]) + (real[2] ? '' : ' got away'), q.x, q.y - 66, colOf(real[1])); return; } if (shown) return;
        if (o && o.hit) tag(name(o.who), q.x, q.y - 66, colOf(o.who)); else if (o) { if (G.t - o.t < 1.8) { tag('Hey!', q.x, q.y - 66, '#fff', INK); return; } el(c, q.x, q.y - 60, 7, 7, '#8b93a3', 1.6); c.strokeStyle = '#fff'; c.lineWidth = 2; c.beginPath(); c.moveTo(q.x - 3, q.y - 63); c.lineTo(q.x + 3, q.y - 57); c.moveTo(q.x + 3, q.y - 63); c.lineTo(q.x - 3, q.y - 57); c.stroke(); }
        if (hide && i === r.me) { pl(c, [[q.x - 11, q.y - 74 - hop], [q.x + 11, q.y - 74 - hop], [q.x, q.y - 58 - hop]], '#e2574c', 2.6); }
        if (i === G.sel) { el(c, q.x, q.y - 67 - hop, 9, 9, '#e2574c', 2.2); tx(c, '?', q.x, q.y - 66.5 - hop, 14, '#fff'); } });
      if (G.flash !== undefined && t - G.flash < 0.5 && !CALM) { c.setTransform(DPR, 0, 0, DPR, 0, 0); c.strokeStyle = GOLD; c.globalAlpha = 1 - (t - G.flash) * 2; c.lineWidth = 10; c.strokeRect(0, 0, cw, ch); c.globalAlpha = 1; }
    }
    // behind the title: a few idle Guses strolling
    const show = new Room('', () => {}); show.add('a', 1); show.add('b', 1); show.start(); const idle = dt => { show.left = 9; show.phase = 'ready'; show.step(dt); G.g = show.guys.map((g, i) => { const q = G.g[i] || { walk: i * 3 }; q.x = g.x; q.y = g.y; q.go = g.go; q.flip = g.flip; if (g.go) q.walk += dt * 44; return q; }); };
    let last = performance.now(); function frame(n) { requestAnimationFrame(frame); const dt = Math.min(0.1, (n - last) / 1000); last = n; update(dt); }
    function update(dt) { G.t += dt; if (net) net.step(dt); if (!G.rd) idle(dt); else for (const q of G.g) { if (q.nx === undefined) continue; q.k = Math.min(1, q.k + dt / 0.12); q.x = q.px + (q.nx - q.px) * q.k; q.y = q.py + (q.ny - q.py) * q.k; if (q.go) q.walk += dt * 44; } draw(G.t); }
    addEventListener('resize', size); size(); if (document.fonts && document.fonts.ready) document.fonts.ready.then(() => { BG = null; });
    title(); homeTo(); if (TOWN) requestAnimationFrame(() => requestAnimationFrame(() => TOWN.ready(window))); requestAnimationFrame(frame); window.FKG = { G, update, solo, get net() { return net; }, world: () => ({ Z, ox, oy }) };
  }
  if (document.readyState !== 'loading') boot(); else addEventListener('DOMContentLoaded', boot);
})();
