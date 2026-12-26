/* Last Seat: the rules. The same file runs on the server (live rooms) and in the page (practice against bots).
   Everyone walks round the car while the music plays. It stops: first to reach a seat gets it. Fewer seats every stop.
   All races are settled in "seconds since the music stopped" as each player saw it, so a slow connection doesn't cost a seat. */
(function (root) {
  const W = 390, H = 530, N = 8, SPD = 235, WALK = 46, TRIP = 0.85, R = Math.random, LOOP = { x: 195, y: 292, a: 66, b: 176 };
  // eight places to sit, four down each side; what is in the way when one is taken out of the game
  const SEATS = [[46, 118], [344, 118], [46, 236], [344, 236], [46, 354], [344, 354], [46, 472], [344, 472]], MID = [195, 306], JUNK = ['pizza', 'paint', 'cactus', 'cat', 'tuba', 'pigeons', 'boxes', 'cake'];
  const PLAN = [7, 5, 3, 2, 1], STOPS = ['Too Slow Avenue', 'Nice Try Street', 'So Close Square', 'Almost There Road', 'Second Place Plaza'], NAMES = ['Walt', 'Pip', 'June', 'Otto', 'Nina', 'Luis', 'Mabel', 'Fitch', 'Rosa', 'Hank'];
  const FITS = ['everyday', 'breton', 'raincoat', 'gardener', 'jumper', 'velvet', 'summer', 'weekend', 'artist', 'gentleman', 'wintercoat', 'pyjamas'];
  const at = s => { const a = s * 6.28319; return [LOOP.x + Math.cos(a) * LOOP.a, LOOP.y + Math.sin(a) * LOOP.b]; };
  const spot = i => i === 8 ? MID : SEATS[i];
  const dist = (a, b) => Math.hypot(a[0] - b[0], a[1] - b[1]);
  const shuffle = a => { for (let i = a.length - 1; i > 0; i--) { const j = Math.floor(R() * (i + 1)); [a[i], a[j]] = [a[j], a[i]]; } return a; }, gauss = () => (R() + R() + R() + R() - 2) / 0.577;
  const where = (g, v) => { if (g.seat < 0 || v <= g.t0) return [g.x, g.y]; const q = spot(g.seat), k = Math.min(1, (v - g.t0) / Math.max(0.01, g.arr - g.t0)); return [g.x + (q[0] - g.x) * k, g.y + (q[1] - g.y) * k]; };

  class Room {
    constructor(code, send, opt) { this.code = code; this.send = send; this.opt = opt || {}; this.G = this.opt.grace || 0; this.players = []; this.phase = 'lobby'; this.n = 0; this.t = 0; this.nextId = 1; this.touched = Date.now(); this.rank = []; }
    all(m) { for (const p of this.players) if (p.on && !p.ai) this.send(p.id, m); }
    get(id) { return this.players.find(p => p.id === id); }
    people() { return this.players.filter(p => p.on && !p.ai); }
    info() { const h = this.people()[0]; return { k: 'room', code: this.code, open: !!this.opt.open, host: h ? h.id : 0, phase: this.phase, left: Math.max(0, this.left || 0), players: this.players.map(p => ({ id: p.id, name: p.name, fit: p.fit, ai: !!p.ai, on: p.on, live: !!p.live })) }; }
    tell() { const m = this.info(); for (const p of this.people()) this.send(p.id, { ...m, you: p.id }); }
    fitFor(f) { const used = this.players.map(p => p.fit); return FITS.includes(f) && !used.includes(f) ? f : FITS.find(q => !used.includes(q)) || FITS[0]; }
    add(name, fit, ai) {
      if (this.players.length >= N) { const i = this.phase === 'lobby' || this.phase === 'gather' || this.phase === 'final' ? this.players.findIndex(p => p.ai || !p.on) : -1; if (i < 0) return null; this.players.splice(i, 1); }
      let n = name, k = 2; while (this.players.some(p => p.name.toLowerCase() === n.toLowerCase())) n = name.slice(0, 10) + ' ' + k++;
      const p = { id: this.nextId++, name: n, fit: this.fitFor(fit), ai: ai ? 1 : 0, on: true, live: false, skill: 0.68 + R() * 0.32 - 0.045 * (this.lvl || 0) }; this.players.push(p); return p;
    }
    fill() { this.lvl = Math.max(0, ...this.people().map(p => p.lvl || 0)); const free = shuffle(NAMES.filter(n => !this.players.some(p => p.name.toLowerCase() === n.toLowerCase()))); while (this.players.length < N) this.add(free.pop(), '', 1); }
    enter(p) { p.on = true; this.touched = Date.now(); this.tell(); if (this.phase !== 'lobby' && this.phase !== 'gather' && this.last) for (const m of this.last) this.send(p.id, m); }
    drop(id) { const p = this.get(id); if (!p) return; p.on = false; if (['lobby', 'gather', 'final'].includes(this.phase)) this.players = this.players.filter(q => q !== p); this.tell(); }
    gather(s) { if (this.phase !== 'lobby' && this.phase !== 'final') return; this.players = this.players.filter(p => p.on && !p.ai); this.fill(); this.phase = 'gather'; this.left = s; this.t = 0; this.tell(); }
    msg(id, m) {
      const p = this.get(id); if (!p || !m) return; this.touched = Date.now();
      if (m.k === 'start') { if (this.people()[0] === p || this.opt.open) this.gather(this.opt.open ? 5 : 3); }
      else if (m.k === 'tap' && p.live) { if (m.r === null || m.r === undefined) { if (this.phase === 'music') this.trip(p); } else if (this.phase === 'grab' && Number.isInteger(m.seat) && Number.isFinite(m.r)) this.claim(p, m.seat, m.r); }
      else if (m.k === 'scare' && !p.live && this.phase === 'music' && !p.scared && this.left > 1.3 && this.t > 1.2 && this.t - this.dipAt > 1.6) { p.scared = 1; this.dip(p.id); }
    }
    begin() { for (const p of this.players) p.live = p.on; this.n = 0; this.rank = []; this.slots = shuffle([0, 1, 2, 3, 4, 5, 6, 7]); this.kinds = shuffle(JUNK.slice()); this.order = shuffle(this.players.filter(p => p.live).map(p => p.id)); this.round(); }
    alive() { return this.players.filter(p => p.live); }
    round() {
      const A = this.alive(), want = PLAN.find(q => q < A.length) || 1; this.n++; this.phase = 'music'; this.t = 0; this.dipAt = 0; this.dir = R() < 0.5 ? 1 : -1; this.v = WALK * (1 + this.n * 0.16);
      this.left = 3.2 + R() * 3.6 + (R() < 0.3 ? R() * 3 : 0); this.dips = []; const tricks = this.n < 2 ? 0 : R() < 0.62 ? (R() < 0.3 ? 2 : 1) : 0; for (let i = 0; i < tricks; i++) this.dips.push(1.4 + R() * (this.left - 2.3)); this.dips = this.dips.filter(d => d < this.left - 0.8).sort((a, b) => a - b);
      this.open = want === 1 ? [8] : this.slots.slice(0, want); this.order = this.order.filter(id => (this.get(id) || {}).live); const s0 = R();
      this.order.forEach((id, i) => { const p = this.get(id); p.s = s0 + i / this.order.length; p.seat = -1; p.sat = -1; p.lock = 0; p.act = null; p.arr = 1e9; p.scared = 0; }); for (const p of this.players) p.scared = 0; this.shut = 0;
      const m = { k: 'round', n: this.n, of: PLAN.length, open: this.open, junk: want === 1 ? [] : this.slots.slice(want).map((q, i) => [q, this.kinds[i]]), s: this.order.map(id => [id, this.get(id).s]), v: this.v, dir: this.dir, st: STOPS[Math.min(4, this.n - 1)] }; this.last = [m]; this.tell(); this.all(m);
    }
    pos(p) { const per = 6.28319 * Math.sqrt((LOOP.a ** 2 + LOOP.b ** 2) / 2); return at(p.s + this.dir * this.v * this.t / per); }
    dip(by) { this.dipAt = this.t; this.all({ k: 'dip', by: by || 0 }); for (const p of this.alive()) if (p.ai && R() < 0.09) this.trip(p, 0.25); }
    trip(p, w) { if (this.t < p.lock) return; p.lock = this.t + TRIP + (w || 0); this.all({ k: 'trip', p: p.id }); }
    stop() {
      this.phase = 'grab'; const pos = []; for (const p of this.alive()) { [p.x, p.y] = this.pos(p); p.t0 = 0; p.lock = Math.max(0, p.lock - this.t); pos.push([p.id, Math.round(p.x), Math.round(p.y)]); if (p.ai || !p.on) p.act = Math.max(0.27, p.skill + gauss() * 0.1) + p.lock; } this.t = 0; this.lastV = 0; const m = { k: 'stop', pos }; this.last = this.last.concat(m); this.all(m);
    }
    taken(i) { return this.players.some(p => p.live && p.sat === i); }
    claim(p, seat, r) {
      if (p.sat >= 0 || !this.open.includes(seat)) return; const el = this.t; r = Math.min(el, Math.max(0.12, el - 0.7, r), 9); r = Math.max(r, p.lock || 0); if (p.seat === seat && p.arr < 1e8) return;
      const [x, y] = where(p, r); p.x = x; p.y = y; p.t0 = r; p.seat = seat; p.arr = Math.max(this.lastV, r + dist([x, y], spot(seat)) / SPD); this.all({ k: 'dash', p: p.id, seat, x: Math.round(x), y: Math.round(y), t: r, a: p.arr });
    }
    choose(p, v) {                                                     // a bot looks for the nearest free seat, and usually notices when somebody is clearly closer
      const [x, y] = where(p, v), free = this.open.filter(i => !this.taken(i)); if (!free.length) return; const cost = i => { const d = dist([x, y], spot(i)); let c = d + R() * 50; for (const q of this.alive()) if (q !== p && q.sat < 0 && q.seat === i && q.arr < v + d / SPD) c += p.skill < 0.74 ? 140 : 50; return c; };
      const s = free.map(i => [cost(i), i]).sort((a, b) => a[0] - b[0])[0][1]; p.x = x; p.y = y; p.t0 = v; p.seat = s; p.arr = v + dist([x, y], spot(s)) / SPD; this.all({ k: 'dash', p: p.id, seat: s, x: Math.round(x), y: Math.round(y), t: v, a: p.arr });
    }
    settle(v) {
      for (let guard = 0; guard < 200; guard++) {
        let e = null, te = v; for (const p of this.alive()) { if (p.sat >= 0) continue; if (p.act !== null && p.act <= te) { te = p.act; e = [p, 0]; } if (p.seat >= 0 && p.arr <= te) { te = p.arr; e = [p, 1]; } } if (!e) break; const p = e[0]; this.lastV = Math.max(this.lastV, te);
        if (e[1] === 0) { p.act = null; this.choose(p, te); continue; }
        const q = spot(p.seat); if (!this.taken(p.seat)) { p.sat = p.seat; p.x = q[0]; p.y = q[1]; p.arr = 1e9; p.act = null; this.all({ k: 'sit', p: p.id, seat: p.sat }); if (this.open.every(i => this.taken(i))) { this.shut = this.t + 0.45; return; } }
        else { const s = p.seat, d = q[0] < 150 ? 1 : q[0] > 240 ? -1 : (R() < 0.5 ? 1 : -1); p.x = q[0] + d * 46; p.y = q[1] + 6; p.seat = -1; p.arr = 1e9; p.lock = te + 0.22; if (p.ai || !p.on) p.act = te + 0.3 + p.skill * 0.35; this.all({ k: 'bump', p: p.id, seat: s, x: Math.round(p.x), y: Math.round(p.y), t: p.lock }); }
      }
    }
    end() {
      const A = this.alive(), up = A.filter(p => p.sat < 0), sat = A.filter(p => p.sat >= 0); let out = up; if (!sat.length) { this.retry = (this.retry || 0) + 1; out = this.retry > 1 ? shuffle(up).slice(1) : []; } else this.retry = 0;
      out.sort((a, b) => (a.ai ? 1 : 0) - (b.ai ? 1 : 0)); for (const p of out) { p.live = false; this.rank.unshift(p.id); } this.phase = 'out'; this.left = out.length ? 2.7 : 1.4; this.t = 0; const m = { k: 'end', out: out.map(p => p.id), st: STOPS[Math.min(4, this.n - 1)], place: this.alive().length + 1 }; this.last = this.last.concat(m); this.all(m); this.tell();
    }
    finish() { const w = this.alive()[0]; if (w) this.rank.unshift(w.id); this.phase = 'final'; const m = { k: 'final', rank: this.rank.map(id => { const p = this.get(id) || {}; return { id, name: p.name || 'Player', fit: p.fit, ai: !!p.ai }; }) }; this.last = [m]; this.all(m); this.tell(); }
    step(dt) {
      if (this.phase === 'lobby' || this.phase === 'final') return; this.t += dt;
      if (this.phase === 'gather') { this.left -= dt; if (this.left <= 0) this.begin(); return; }
      if (this.phase === 'music') { this.left -= dt; while (this.dips.length && this.t >= this.dips[0]) { this.dips.shift(); if (this.t - this.dipAt > 1.2 && this.left > 0.8) this.dip(0); } if (this.left <= 0) this.stop(); return; }
      if (this.phase === 'grab') { if (!this.shut) this.settle(this.t - this.G); if ((this.shut && this.t >= this.shut) || this.t > 5.5 + this.G) this.end(); return; }
      if (this.phase === 'out') { this.left -= dt; if (this.left <= 0) { if (this.alive().length > 1) this.round(); else this.finish(); } }
    }
  }
  const api = { Room, W, H, N, SPD, TRIP, SEATS, MID, LOOP, FITS, STOPS, at, spot, dist, where }; if (typeof module !== 'undefined' && module.exports) module.exports = api; else root.SEAT = api;
})(typeof window !== 'undefined' ? window : globalThis);
