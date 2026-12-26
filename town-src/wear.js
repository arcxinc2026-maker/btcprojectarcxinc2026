/* What Gus is wearing: one hat and one extra, bought in town, drawn on him wherever he is the player */
const WEAR = (() => {
  const I = '#161b2b', S = (c, w) => { c.strokeStyle = I; c.lineWidth = w || 0.9; c.lineJoin = 'round'; }, P = (c, col, f) => { c.fillStyle = col; c.beginPath(); f(); c.closePath(); c.fill(); c.stroke(); }, R = (c, x, y, w, h, col, r) => P(c, col, () => c.roundRect(x, y, w, h, r || 0));
  const dome = (c, col, y, r) => P(c, col, () => { c.arc(-1, y, r, Math.PI, 0); });
  // origin = the middle of his head (about 9 across), facing right; b = seen from behind
  const HATS = {
    beanie: { name: 'Red beanie', cost: 6, d: c => { dome(c, '#c63e2c', -5, 11); R(c, -13, -7, 24, 5, '#e2604c', 2); P(c, '#fff', () => c.arc(-1, -17, 3.2, 0, 7)); } },
    party: { name: 'Party hat', cost: 6, d: c => { P(c, '#D5A445', () => { c.moveTo(-8, -9); c.lineTo(7, -10); c.lineTo(-1, -28); }); for (const [x, y] of [[-3, -13], [3, -14], [-1, -20]]) { c.fillStyle = '#e5484d'; c.beginPath(); c.arc(x, y, 1.5, 0, 7); c.fill(); } P(c, '#7cc6ec', () => c.arc(-1, -28, 2.4, 0, 7)); } },
    cap: { name: 'Blue cap', cost: 8, d: (c, b) => { dome(c, '#2f6fde', -6, 11); if (!b) R(c, 6, -9, 13, 3, '#2457b5', 1.5); } },
    beret: { name: 'Beret', cost: 8, d: c => { c.save(); c.translate(-2, -11); c.rotate(-0.16); P(c, '#8f2f3b', () => c.ellipse(0, 0, 13, 5, 0, 0, 7)); c.restore(); R(c, -3, -18, 2, 4, '#8f2f3b'); } },
    santa: { name: 'Santa hat', cost: 8, d: c => { P(c, '#C8412F', () => { c.moveTo(-9, -9); c.lineTo(8, -10); c.quadraticCurveTo(1, -27, -13, -21); c.quadraticCurveTo(-6, -17, -9, -9); }); R(c, -10.5, -11.5, 20, 4, '#FBF8F1', 1); P(c, '#FBF8F1', () => c.arc(-13.5, -21, 3, 0, 7)); } },
    straw: { name: 'Straw hat', cost: 10, d: c => { P(c, '#e3bd6a', () => c.ellipse(-1, -9, 19, 4, 0, 0, 7)); dome(c, '#ecca7c', -9, 9.5); R(c, -10.5, -12.5, 19, 3.4, '#c63e2c'); } },
    hard: { name: 'Hard hat', cost: 10, d: c => { dome(c, '#f2c94c', -6, 11.5); R(c, -14, -8, 29, 3.4, '#f2c94c', 1.5); R(c, -3, -19, 4, 11, '#fbe08a', 1.5); } },
    chef: { name: 'Chef\u2019s hat', cost: 12, d: c => { P(c, '#fff', () => { c.moveTo(-9, -12); c.bezierCurveTo(-20, -18, -13, -30, -5, -25); c.bezierCurveTo(-3, -33, 6, -31, 6, -25); c.bezierCurveTo(14, -27, 16, -16, 8, -12); }); R(c, -10, -13, 19, 6, '#f1ede2', 1); } },
    top: { name: 'Top hat', cost: 18, d: c => { R(c, -9, -30, 17, 21, '#252a39', 1.5); R(c, -9, -15, 17, 4, '#8f2f3b'); R(c, -15, -11, 29, 3.4, '#252a39', 1.7); } },
    crown: { name: 'Gold crown', cost: 150, d: c => { P(c, '#ffd23f', () => { c.moveTo(-10, -8); c.lineTo(-12, -22); c.lineTo(-6, -16); c.lineTo(-1, -25); c.lineTo(4, -16); c.lineTo(10, -22); c.lineTo(8, -8); }); for (const [x, q] of [[-6, '#e5484d'], [-1, '#2f6fde'], [4, '#e5484d']]) P(c, q, () => c.arc(x, -11.5, 1.6, 0, 7)); } } };
  const EXTRAS = {
    bow: { name: 'Bow tie', cost: 6, d: (c, b) => { if (b) return; P(c, '#e5484d', () => { c.moveTo(-3, 11.5); c.lineTo(-11, 7.5); c.lineTo(-11, 16); }); P(c, '#e5484d', () => { c.moveTo(-3, 11.5); c.lineTo(5, 7.5); c.lineTo(5, 16); }); P(c, '#b8322a', () => c.arc(-3, 11.7, 2, 0, 7)); } },
    scarf: { name: 'Striped scarf', cost: 8, d: (c, b) => { const s = (x, y, w, h) => { R(c, x, y, w, h, '#2aa876', 1.5); c.fillStyle = '#F3E9D5'; for (let v = y + 2; v < y + h - 1; v += 4.4) c.fillRect(x + 0.6, v, w - 1.2, 1.9); }; const ox = b ? 0 : -3; s(ox - 9, 7, 18, 6); s(ox + (b ? -7 : 2), 12, 6, 17); } },
    shades: { name: 'Sunglasses', cost: 10, d: (c, b) => { if (b) return; R(c, -0.5, -5.2, 10.5, 6.4, '#1b1e2b', 2); c.fillStyle = 'rgba(255,255,255,.4)'; c.fillRect(1.4, -4, 2.4, 1.7); c.beginPath(); c.moveTo(0, -3.4); c.lineTo(-8, -4); c.lineWidth = 1.7; c.stroke(); } },
    tash: { name: 'Fake moustache', cost: 10, d: (c, b) => { if (b) return; P(c, '#3a2415', () => { c.moveTo(6, 5.6); c.bezierCurveTo(1, 3.4, -3, 7, -5, 5); c.bezierCurveTo(-4, 11, 3, 11, 6, 8); c.bezierCurveTo(9, 11, 14, 10, 15, 5); c.bezierCurveTo(12, 7, 10, 4, 6, 5.6); }); } },
    phones: { name: 'Headphones', cost: 14, d: (c, b) => { c.strokeStyle = I; c.lineWidth = 4; c.beginPath(); c.arc(0, 0, 11.5, Math.PI * 1.06, Math.PI * 1.94); c.stroke(); c.strokeStyle = '#D94B38'; c.lineWidth = 2.4; c.stroke(); S(c); if (b) { R(c, -13.5, -3, 5, 9, '#D94B38', 2); R(c, 8.5, -3, 5, 9, '#D94B38', 2); } else R(c, -4, -4, 7, 9.5, '#D94B38', 2.5); } } };
  const FITCOST = { everyday: 0, breton: 10, artist: 12, weekend: 12, raincoat: 15, gardener: 15, summer: 15, pyjamas: 15, jumper: 18, wintercoat: 20, gentleman: 25, velvet: 90, gold: 0 };
  const J = (k, d) => { try { return JSON.parse(localStorage.getItem(k)) || d; } catch (e) { return d; } }, W = (k, v) => { try { localStorage.setItem(k, JSON.stringify(v)); } catch (e) {} };
  let cur = J('gus-acc', {});
  const put = (c, a, back) => { if (!a) return; S(c); if (a.extra && EXTRAS[a.extra]) { c.save(); EXTRAS[a.extra].d(c, back); c.restore(); } S(c); if (a.hat && HATS[a.hat]) { c.save(); HATS[a.hat].d(c, back); c.restore(); } };
  const bare = gus;
  gus = function (c, x, fy, pose, o) {                         // he is drawn as always, then his things go on top
    bare(c, x, fy, pose, o); const a = o && 'acc' in o ? o.acc : window.CITY_GAME ? cur : null; if (!a || (!a.hat && !a.extra)) return;
    c.save(); c.translate(x, fy); if (o && o.flip) c.scale(-1, 1); if (pose === 'lie') c.rotate(-Math.PI / 2); c.translate(3, pose === 'sit' ? -(o && o.seat !== undefined ? o.seat : 16) - 43 : -59); put(c, a); c.restore();
  };
  return { HATS, EXTRAS, FITCOST, get now() { return cur; }, set(slot, id) { cur = Object.assign({}, cur, { [slot]: id }); W('gus-acc', cur); }, owned: () => J('gus-acc-owned', []), own(id) { const o = J('gus-acc-owned', []); if (!o.includes(id)) o.push(id); W('gus-acc-owned', o); }, back: c => { c.save(); c.translate(0, -66); put(c, cur, true); c.restore(); } };
})();
