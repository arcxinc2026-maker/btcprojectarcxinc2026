const { Room, SPOTS } = require('./core.js'); let S = {}; const n = 400;
for (const mode of ['aihide', 'aiall']) { let caught = 0, hid = 0, slices = 0, why = {}, len = 0, r = 0, shots=0;
  for (let i = 0; i < n; i++) { const m = new Room('X', () => {}); for (let k = 0; k < 4; k++) m.add('P' + k, 1); m.start(); m.turns = []; const t0 = 0; let t = 0; while (m.phase !== 'reveal' && t < 200) { m.step(0.05); t += 0.05; if (mode === 'aihide') m.think = 99; } r++; len += t; why[m.last.why] = (why[m.last.why] || 0) + 1; for (const w of m.last.who) { hid++; caught += w[2]; slices += w[3]; } }
  console.log(mode, 'caught', (caught / hid).toFixed(2), 'slices each', (slices / hid).toFixed(2), 'secs', (len / r).toFixed(0), why); }
