/* same player, different connection: does lag win or lose seats? Each fake phone only knows what has reached it. */
const S = require('./core.js'), GAMES = +process.argv[2] || 3000;
function run(lags, react, games) {
  const place = lags.map(() => 0), win = lags.map(() => 0), r1 = lags.map(() => 0);
  for (let g = 0; g < games; g++) {
    let T = 0; const q = [], C = {}, room = new S.Room('X', (id, m) => { const c = C[id]; if (c) q.push([T + c.lag, () => hear(c, m)]); }, { grace: 0.3 }), at = (d, f) => q.push([T + d, f]);
    const hear = (c, m) => { if (m.k === 'round') { c.open = m.open; c.sat = {}; c.ph = 'music'; c.live = m.s.some(z => z[0] === c.id); c.mine = null; c.done = 0; c.n = m.n; } else if (m.k === 'stop') { c.ph = 'grab'; c.t0 = T; const z = m.pos.find(z => z[0] === c.id); if (z) { c.p = [z[1], z[2]]; c.next = react(); } } else if (m.k === 'sit') { c.sat[m.seat] = 1; if (m.p === c.id) c.done = 1; } else if (m.k === 'bump' && m.p === c.id) { c.mine = null; c.p = [m.x, m.y]; c.next = Math.max(T - c.t0, m.t) + 0.12; } else if (m.k === 'end') { c.ph = 'out'; if (m.out.includes(c.id) && c.n === 1) r1[c.i]++; } else if (m.k === 'final') c.rank = m.rank.findIndex(z => z.id === c.id) + 1; };
    lags.forEach((l, i) => { const p = room.add('P' + i, ''); C[p.id] = { id: p.id, i, lag: l, ph: '' }; }); room.gather(0.5); const L = Object.values(C); let k = 0;
    while (room.phase !== 'final' && k++ < 20000) { T += 0.0167; for (let i = q.length - 1; i >= 0; i--) if (q[i][0] <= T) { q[i][2] = 1; } const due = q.filter(z => z[2]).sort((a, b) => a[0] - b[0]); for (const z of due) { q.splice(q.indexOf(z), 1); z[1](); } for (const c of L) if (c.live && c.ph === 'grab' && !c.done && !c.mine && T - c.t0 >= c.next) { const f = c.open.filter(i => !c.sat[i]).sort((a, b) => S.dist(c.p, S.spot(a)) - S.dist(c.p, S.spot(b)))[0]; if (f !== undefined) { c.mine = 1; const m = { k: 'tap', seat: f, r: T - c.t0 }; at(c.lag, () => room.msg(c.id, m)); } } if (k % 2) room.step(0.0333); }
    T += 1; for (const z of q) z[1](); L.forEach(c => { place[c.i] += c.rank || 8; if (c.rank === 1) win[c.i]++; });
  }
  return lags.map((l, i) => `${Math.round(l * 1000)}ms: wins ${(win[i] / games * 100).toFixed(1)}%  avg place ${(place[i] / games).toFixed(2)}  out first ${(r1[i] / games * 100).toFixed(1)}%`).join(' | ');
}
const G = m => () => Math.max(0.2, m + (Math.random() + Math.random() - 1) * 0.15);
for (const [n, m] of [['quick 0.45s', 0.45], ['ordinary 0.75s', 0.75]]) { console.log(n); for (const l of [[0, 0, 0], [0.02, 0.02, 0.25], [0.02, 0.08, 0.15], [0.02, 0.02, 0.4]]) console.log('   ', run(l, G(m), GAMES)); }
