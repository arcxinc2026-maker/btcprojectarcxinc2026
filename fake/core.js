/* Fake Gus: the rules. The same file runs on the server (rooms of friends) and in the page (practice against the computer). */
(function (root) {
  const W = 390, H = 600, SPEED = 44, HOLD = 1.6, READY = 7, PLAY = 75, REVEAL = 8, CROWD = 24, MAX = 8;
  // where the pizza slices are: the point in front of each thing in the square
  const SPOTS = [['pizza cart', 72, 128], ['newsstand', 200, 112], ['hoop', 322, 132], ['bench', 62, 272], ['phone box', 334, 286], ['fountain', 198, 360], ['coffee van', 78, 446], ['mailbox', 206, 500], ['tree', 322, 470]];
  const POOL = { x: 198, y: 300, a: 58, b: 30 }, SPOTR = 32, R = Math.random;
  const FITS = ['everyday', 'breton', 'artist', 'gentleman', 'gardener', 'weekend', 'raincoat', 'summer', 'jumper', 'wintercoat'];
  const clampX = x => Math.max(20, Math.min(W - 20, x)), clampY = y => Math.max(98, Math.min(H - 22, y));
  const wet = (x, y, m) => ((x - POOL.x) / (POOL.a + (m || 0))) ** 2 + ((y - POOL.y) / (POOL.b + (m || 0))) ** 2 < 1;
  const nearSpot = (x, y) => SPOTS.findIndex(s => ((x - s[1]) / SPOTR) ** 2 + ((y - s[2]) / 20) ** 2 < 1);
  const standAt = i => { for (;;) { const s = SPOTS[i], a = R() * 6.283, r = Math.sqrt(R()) * 0.8, x = s[1] + Math.cos(a) * SPOTR * r, y = s[2] + Math.sin(a) * 18 * r; if (!wet(x, y, 11)) return [x, y]; } };
  const anywhere = () => { for (;;) { const x = 24 + R() * (W - 48), y = 100 + R() * (H - 126); if (!wet(x, y, 12)) return [x, y]; } };
  const shuffle = a => { for (let i = a.length - 1; i > 0; i--) { const j = Math.floor(R() * (i + 1)); [a[i], a[j]] = [a[j], a[i]]; } return a; };

  class Room {
    // send(pid, message) delivers to one player
    constructor(code, send, opt) { this.code = code; this.send = send; this.opt = opt || {}; this.players = []; this.phase = 'lobby'; this.round = 0; this.rounds = 0; this.guys = []; this.left = 0; this.acc = 0; this.nextId = 1; this.touched = Date.now(); }
    all(m) { for (const p of this.players) if (p.on && !p.ai) this.send(p.id, m); }
    get(id) { return this.players.find(p => p.id === id); }
    host() { return this.players.find(p => p.on && !p.ai); }
    info() { const h = this.host(); return { k: 'room', code: this.code, host: h ? h.id : 0, phase: this.phase, round: this.round, rounds: this.rounds, spotter: this.spotter || 0, players: this.players.map(p => ({ id: p.id, name: p.name, score: p.score, on: p.on, ai: !!p.ai })) }; }
    tell() { const m = this.info(); for (const p of this.players) if (p.on && !p.ai) this.send(p.id, { ...m, you: p.id }); }
    add(name, ai) {
      if (this.players.length >= MAX) { const gone = this.players.findIndex(p => !p.on); if (this.phase !== 'lobby' || gone < 0) return null; this.players.splice(gone, 1); }
      let n = name, k = 2; while (this.players.some(p => p.name.toLowerCase() === n.toLowerCase())) n = name.slice(0, 10) + ' ' + k++;
      const p = { id: this.nextId++, name: n, score: 0, on: true, ai: ai ? 1 : 0, left: 0 }; this.players.push(p); return p;
    }
    enter(p) {                                                        // arrived, or back after a dropped connection
      p.on = true; this.touched = Date.now(); this.tell();
      if (this.phase === 'ready' || this.phase === 'play') { this.deal(p); for (const g of this.guys) if (g.out) this.send(p.id, { k: 'out', g: g.id, hit: g.out === 2, who: g.out === 2 ? g.p : 0, left: this.shots, quiet: 1 }); }
      if (this.phase === 'reveal' || this.phase === 'final') this.send(p.id, this.last);
    }
    drop(id) { const p = this.get(id); if (!p) return; p.on = false; p.left = Date.now(); if (this.phase === 'lobby') this.players = this.players.filter(q => q !== p); this.tell(); }
    order() { const on = this.players.filter(p => p.on); if (this.opt.practice) return [on.find(p => p.ai).id, on.find(p => !p.ai).id]; const ids = shuffle(on.map(p => p.id)); return ids.length < 3 ? ids.concat(ids) : ids; }
    start() { if (this.phase !== 'lobby' && this.phase !== 'final') return false; this.players = this.players.filter(p => p.on); if (this.players.length < 2) return false; for (const p of this.players) p.score = 0; this.turns = this.order(); this.rounds = this.turns.length; this.round = 0; this.next(); return true; }
    next() {
      while (this.turns.length) { const id = this.turns.shift(), s = this.get(id); this.round++; if (!s || !s.on) continue; if (this.players.filter(p => p.on).length < 2) break; return this.begin(id); }
      this.phase = 'final'; this.left = 0; this.last = { k: 'final', table: this.players.map(p => ({ id: p.id, name: p.name, score: p.score })).sort((a, b) => b.score - a.score) }; this.tell(); this.all(this.last);
    }
    begin(spotter) {
      this.spotter = spotter; this.phase = 'ready'; this.left = READY; this.dings = 0; this.ran = 0; this.fit = Math.floor(R() * FITS.length); this.think = 9;
      const hid = this.players.filter(p => p.on && p.id !== spotter), n = CROWD + Math.floor(hid.length / 2); this.hid = hid.map(p => p.id); this.shots = hid.length + 2;
      this.guys = Array.from({ length: n }, () => { const [x, y] = anywhere(); return { x, y, tx: x, ty: y, wait: R() * 3, flip: R() < 0.5, p: 0, hold: 0, sus: 0, out: 0 }; }); shuffle(this.guys); this.guys.forEach((g, i) => { g.id = i; });
      const pick = shuffle(this.guys.slice()); hid.forEach((p, i) => { const g = pick[i]; g.p = p.id; g.list = shuffle(SPOTS.map((s, j) => j)).slice(0, 3); g.got = []; g.ai = p.ai; p.gain = 0; }); const s = this.get(spotter); s.gain = 0; this.need = hid.length * 3;
      this.tell(); for (const p of this.players) if (p.on && !p.ai) this.deal(p); this.snap();
    }
    mine(id) { return this.guys.find(g => g.p === id); }
    deal(p) { const g = this.mine(p.id); this.send(p.id, { k: 'round', round: this.round, rounds: this.rounds, phase: this.phase, left: this.left, role: p.id === this.spotter ? 'spot' : g ? 'hide' : 'watch', me: g ? g.id : -1, list: g ? g.list : [], got: g ? g.got : [], shots: this.shots, need: this.need, dings: this.dings, fit: this.fit }); }
    snap() { const a = []; for (const g of this.guys) a.push(Math.round(g.x * 2), Math.round(g.y * 2), (g.go ? 1 : 0) | (g.flip ? 2 : 0) | (g.out ? 4 : 0)); this.all({ k: 's', l: Math.max(0, Math.round(this.left * 10) / 10), a }); }
    msg(id, m) {
      const p = this.get(id); if (!p || !m) return; this.touched = Date.now();
      if (m.k === 'start') { if (this.host() === p) this.start(); }
      else if (m.k === 'lobby') { if (this.host() === p && this.phase === 'final') { this.phase = 'lobby'; this.players = this.players.filter(q => q.on); for (const q of this.players) q.score = 0; this.tell(); } }
      else if (m.k === 'go' && (this.phase === 'play' || this.phase === 'ready')) { const g = this.mine(id); if (!g || g.out || !Number.isFinite(m.x) || !Number.isFinite(m.y)) return; this.sendTo(g, m.x, m.y); }
      else if (m.k === 'spot' && this.phase === 'play' && id === this.spotter) this.accuse(this.guys[m.g]);
    }
    sendTo(g, x, y) { x = clampX(x); y = clampY(y); const s = nearSpot(x, y); if (s >= 0) [x, y] = standAt(s); if (wet(x, y, 11)) { const a = Math.atan2((y - POOL.y) / POOL.b, (x - POOL.x) / POOL.a); x = POOL.x + Math.cos(a) * (POOL.a + 12); y = POOL.y + Math.sin(a) * (POOL.b + 12); } g.tx = x; g.ty = y; g.hold = 0; }
    accuse(g) {
      if (!g || g.out || this.shots <= 0) return; this.shots--; const hit = !!g.p; g.out = hit ? 2 : 1; const s = this.get(this.spotter);
      if (hit) { g.tx = g.x; g.ty = g.y; if (s) { s.score += 3; s.gain += 3; } }
      this.all({ k: 'out', g: g.id, hit, who: hit ? g.p : 0, left: this.shots }); if (hit) this.tell(); this.check();
    }
    check() { const h = this.guys.filter(g => g.p); if (h.every(g => g.out)) return this.reveal('caught'); if (h.every(g => g.out || g.got.length >= 3)) return this.reveal('away'); if (this.shots <= 0) return this.reveal('shots'); }
    reveal(why) {
      if (this.phase !== 'play') return; this.phase = 'reveal'; this.left = REVEAL;
      for (const g of this.guys) if (g.p && !g.out) { const p = this.get(g.p); if (p) { p.score += 2; p.gain += 2; } }
      this.last = { k: 'reveal', why, who: this.guys.filter(g => g.p).map(g => [g.id, g.p, g.out ? 1 : 0, g.got.length]), gain: this.players.map(p => [p.id, p.gain || 0]) }; this.tell(); this.all(this.last);
    }
    // how a computer Gus passes the time: strolls, stops at things, now and then changes his mind
    stroll(g) { const r = R(); if (r < 0.62) [g.tx, g.ty] = standAt(Math.floor(R() * SPOTS.length)); else if (r < 0.8) { const a = R() * 6.283, d = 30 + R() * 60; this.sendTo(g, g.x + Math.cos(a) * d, g.y + Math.sin(a) * d); } else [g.tx, g.ty] = anywhere(); g.wait = 1.2 + R() * R() * 5; }
    sneak(g) { const todo = g.list.filter(i => !g.got.includes(i)); if (todo.length && R() < 0.62) { [g.tx, g.ty] = standAt(todo[Math.floor(R() * todo.length)]); g.wait = HOLD + 0.2 + R() * 1.4; } else this.stroll(g); }
    spotterAI(dt) {                                                   // only uses what a person could see: who was standing at a slice when one went missing
      this.think -= dt; if (this.think > 0) return; const c = this.guys.filter(g => !g.out).sort((a, b) => b.sus - a.sus), late = this.left < 14; if (!c.length || (c[0].sus < 2 && !late)) { this.think = 1.5; return; }
      const pick = R() < 0.6 ? c[0] : c[Math.floor(R() * Math.min(4, c.length))]; this.think = late ? 4 + R() * 2 : 8 + R() * 6; this.accuse(pick);
    }
    step(dt) {
      if (this.phase === 'lobby' || this.phase === 'final') return; this.left -= dt; const live = this.phase === 'play';
      if (this.phase !== 'reveal') for (const g of this.guys) {
        const dx = g.tx - g.x, dy = g.ty - g.y, d = Math.hypot(dx, dy); g.go = 0; if (g.out === 2) continue;
        if (d > 1.5) { g.go = 1; const m = Math.min(d, SPEED * dt); let nx = g.x + dx / d * m, ny = g.y + dy / d * m; if (wet(nx, ny, 10)) { const ex = (g.x - POOL.x) / POOL.a ** 2, ey = (g.y - POOL.y) / POOL.b ** 2, el = Math.hypot(ex, ey) || 1; let tx = -ey / el, ty = ex / el; if (tx * dx + ty * dy < 0) { tx = -tx; ty = -ty; } nx = g.x + tx * m + ex / el * m * 0.3; ny = g.y + ty * m + ey / el * m * 0.3; } if (Math.abs(dx) > 3) g.flip = dx < 0; g.x = clampX(nx); g.y = clampY(ny);
          if ((!g.p || g.ai) && R() < dt * 0.05) (g.ai ? this.sneak(g) : this.stroll(g)); }
        else {
          const at = nearSpot(g.x, g.y); g.hold += dt;
          if (live && g.p && at >= 0 && g.list.includes(at) && !g.got.includes(at) && g.hold >= HOLD) { g.got.push(at); this.dings++; const p = this.get(g.p); if (p) { p.score++; p.gain++; } for (const q of this.guys) if (nearSpot(q.x, q.y) >= 0 && !q.go && q.hold >= HOLD) q.sus += 0.9 + R() * 0.4; if (p && p.on && !p.ai) this.send(p.id, { k: 'got', got: g.got }); this.all({ k: 'ding', n: this.dings, need: this.need }); this.check(); if (this.phase !== 'play') return; }
          const away = g.p && !g.ai && !(this.get(g.p) || {}).on; if (!g.p || g.ai || away) { g.wait -= dt; if (g.wait <= 0) { g.hold = 0; if (g.ai) this.sneak(g); else this.stroll(g); } }      // someone who drops out carries on as an ordinary Gus
        }
      }
      if (live) { const s = this.get(this.spotter); if (s && s.ai) { this.spotterAI(dt); if (this.phase !== 'play') return; } if (!s || (!s.on && Date.now() - s.left > 12000)) return this.reveal('gone'); }
      if (this.left <= 0) { if (this.phase === 'ready') { this.phase = 'play'; this.left = PLAY; for (const g of this.guys) g.hold = 0; this.all({ k: 'play' }); this.tell(); } else if (live) this.reveal('time'); else this.next(); }
      this.acc += dt; if (this.acc >= 0.1) { this.acc = 0; if (this.phase === 'ready' || this.phase === 'play') this.snap(); }
    }
  }
  const api = { Room, W, H, SPOTS, POOL, SPOTR, FITS, HOLD, PLAY, MAX, nearSpot };
  if (typeof module !== 'undefined' && module.exports) module.exports = api; else root.FAKE = api;
})(typeof window !== 'undefined' ? window : globalThis);
