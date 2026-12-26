/* Last Seat's band. Every part is played into any audio context, so record.py can record it into the loops the game plays.
   Five arrangements of one tune: busker, funk, horns, rush hour, and a sneaky duel for the last chair. */
(function (root) {
  const BPM = [106, 113, 121, 130, 116], KEY = [0, 2, 3, 5, 0], BARS = 8, hz = n => 440 * Math.pow(2, (n - 69) / 12);
  const CH = { Am: [57, 60, 64, 67], D9: [54, 60, 64, 69], F: [53, 57, 60, 64], G: [55, 59, 62, 65], E7: [56, 62, 64, 67], Dm: [57, 60, 62, 65] }, ROOT = { Am: 45, D9: 50, F: 41, G: 43, E7: 40, Dm: 50 };
  const PROG = ['Am', 'D9', 'Am', 'D9', 'F', 'G', 'Am', 'E7'], DUEL = ['Am', 'Am', 'Dm', 'Am', 'F', 'E7', 'Am', 'E7'];
  // step (16ths across a bar), semitones above the root, length in steps
  const BASS = [[0, 0, 2], [3, 0, 1], [6, 12, 1], [7, 10, 1], [10, 7, 2], [13, 10, 1], [14, 12, 1]], WALKUP = [[0, 0, 2], [3, 0, 1], [6, 12, 1], [8, 0, 1], [10, 2, 1], [12, 3, 1], [14, 4, 2]], SNEAK = [[0, 0, 1], [4, 7, 1], [8, 0, 1], [12, 6, 1], [14, 7, 1]];
  // the tune: bar, step, note, length
  const TUNE = [[0, 0, 76, 2], [0, 3, 74, 1], [0, 4, 72, 2], [0, 7, 69, 3], [0, 12, 72, 1], [0, 14, 74, 2], [1, 0, 76, 3], [1, 4, 78, 2], [1, 7, 76, 4], [2, 0, 76, 2], [2, 3, 74, 1], [2, 4, 72, 2], [2, 7, 69, 3], [2, 12, 67, 1], [2, 14, 69, 5], [4, 0, 81, 3], [4, 4, 79, 2], [4, 7, 76, 3], [4, 12, 77, 1], [4, 14, 76, 2], [5, 0, 74, 3], [5, 4, 71, 2], [5, 7, 74, 5], [6, 0, 76, 1], [6, 2, 76, 1], [6, 4, 79, 2], [6, 7, 76, 1], [6, 8, 74, 1], [6, 10, 72, 1], [6, 12, 69, 3], [7, 4, 71, 1], [7, 6, 74, 1], [7, 8, 76, 1], [7, 10, 79, 1], [7, 12, 80, 4]];
  const CREEP = [[0, 2, 69, 1], [0, 6, 72, 1], [0, 10, 71, 1], [0, 14, 72, 1], [1, 2, 76, 3], [2, 2, 74, 1], [2, 6, 77, 1], [2, 10, 76, 1], [2, 14, 74, 1], [3, 2, 72, 3], [4, 2, 72, 1], [4, 6, 69, 1], [4, 10, 72, 1], [4, 14, 77, 1], [5, 2, 76, 4], [6, 2, 81, 1], [6, 6, 76, 1], [6, 10, 72, 1], [6, 14, 69, 1], [7, 2, 68, 1], [7, 6, 71, 1], [7, 10, 74, 1], [7, 14, 80, 2]];
  let seed = 7; const rnd = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
  function band(ctx, dest, solo) {
    seed = 7; const sr = ctx.sampleRate, noise = ctx.createBuffer(1, sr, sr), nd = noise.getChannelData(0); for (let i = 0; i < sr; i++) nd[i] = rnd() * 2 - 1;
    const mix = ctx.createGain(); mix.gain.value = 0.4; mix.connect(dest);
    const len = Math.floor(sr * 0.7), room = ctx.createBuffer(2, len, sr); for (let c = 0; c < 2; c++) { const d = room.getChannelData(c); for (let i = 0; i < len; i++) d[i] = (rnd() * 2 - 1) * Math.pow(1 - i / len, 3.2); } const verb = ctx.createConvolver(), vg = ctx.createGain(), vh = ctx.createBiquadFilter(); verb.buffer = room; vg.gain.value = 0.3; vh.type = 'highpass'; vh.frequency.value = 350; verb.connect(vh); vh.connect(vg); vg.connect(mix);
    const chan = (g, pan, wet) => { const a = ctx.createGain(); a.gain.value = g; let z = a; if (pan && ctx.createStereoPanner) { z = ctx.createStereoPanner(); z.pan.value = pan; a.connect(z); } z.connect(mix); if (wet) { const w = ctx.createGain(); w.gain.value = wet; z.connect(w); w.connect(verb); } return a; };
    const C = { drum: chan(1, 0, 0.07), hat: chan(1, 0.25, 0.05), bass: chan(1, 0, 0), keys: chan(1, -0.3, 0.35), clav: chan(1, 0.4, 0.15), horn: chan(1, 0.12, 0.4), lead: chan(1, 0, 0.4), perc: chan(1, -0.45, 0.2) }; if (solo) for (const k in C) if (k !== solo) C[k].gain.value = 0;
    const osc = (type, f, t, d, to, det) => { const o = ctx.createOscillator(); o.type = type; o.frequency.setValueAtTime(f, t); if (det) o.detune.value = det; o.connect(to); o.start(t); o.stop(t + d); return o; };
    const env = (t, a, peak, d, to, hold) => { const g = ctx.createGain(); g.gain.setValueAtTime(0.0001, t); g.gain.linearRampToValueAtTime(peak, t + a); if (hold) g.gain.setTargetAtTime(peak * 0.75, t + a, 0.08); g.gain.setTargetAtTime(0.0001, t + Math.max(a, d), hold ? 0.03 : 0.04); g.connect(to); return g; };
    const pluck = (t, peak, d, to) => { const g = ctx.createGain(); g.gain.setValueAtTime(0.0001, t); g.gain.linearRampToValueAtTime(peak, t + 0.004); g.gain.exponentialRampToValueAtTime(0.0002, t + d); g.connect(to); return g; };
    const filt = (type, f, q, to) => { const b = ctx.createBiquadFilter(); b.type = type; b.frequency.value = f; b.Q.value = q; b.connect(to); return b; };
    const nz = (t, d, to) => { const s = ctx.createBufferSource(); s.buffer = noise; s.connect(to); s.start(t, rnd() * 0.5, d); };
    return {
      kick(t, v) { const o = osc('sine', 150, t, 0.3, pluck(t, v, 0.26, C.drum)); o.frequency.exponentialRampToValueAtTime(50, t + 0.09); const k = osc('triangle', 420, t, 0.05, pluck(t, v * 0.35, 0.04, C.drum)); k.frequency.exponentialRampToValueAtTime(120, t + 0.03); },
      snare(t, v) { nz(t, 0.2, filt('bandpass', 2300, 0.6, pluck(t, v * 1.1, 0.17, C.drum))); const o = osc('triangle', 230, t, 0.12, pluck(t, v * 0.55, 0.1, C.drum)); o.frequency.exponentialRampToValueAtTime(165, t + 0.06); },
      clap(t, v) { for (const d of [0, 0.011, 0.023]) nz(t + d, 0.12, filt('bandpass', 1500, 1.1, pluck(t + d, v * 0.7, d ? 0.11 : 0.02, C.drum))); },
      hat(t, v, open) { nz(t, open ? 0.24 : 0.06, filt('highpass', 7200, 0.7, pluck(t, v, open ? 0.22 : 0.045, C.hat))); },
      shake(t, v) { nz(t, 0.08, filt('bandpass', 5600, 1.4, env(t, 0.018, v, 0.03, C.perc))); },
      bell(t, v) { const f = filt('bandpass', 850, 1.6, pluck(t, v, 0.16, C.perc)); osc('square', 562, t, 0.18, f); osc('square', 845, t, 0.18, f); },
      block(t, v, hi) { osc('sine', hi ? 1180 : 820, t, 0.08, pluck(t, v, 0.07, C.perc)); },
      bass(t, n, d, v) { const g = env(t, 0.006, v, d, C.bass), f = filt('lowpass', 300, 5, g); f.frequency.setValueAtTime(1500, t); f.frequency.exponentialRampToValueAtTime(340, t + 0.16); osc('sawtooth', hz(n), t, d + 0.25, f); osc('square', hz(n), t, d + 0.25, f, -6); },
      keys(t, notes, d, v) { for (const n of notes) { const g = env(t, 0.005, v, d, C.keys, 1), c = osc('sine', hz(n), t, d + 0.3, g), m = ctx.createGain(); m.gain.setValueAtTime(hz(n) * 1.5, t); m.gain.exponentialRampToValueAtTime(hz(n) * 0.15, t + 0.35); m.connect(c.frequency); osc('sine', hz(n), t, d + 0.3, m); const tg = pluck(t, v * 0.14, 0.12, C.keys); osc('sine', hz(n) * 5, t, 0.14, tg); } },
      clav(t, notes, v) { for (const n of notes) { const f = filt('bandpass', 1700, 1.3, pluck(t, v, 0.11, C.clav)); osc('square', hz(n), t, 0.13, f); osc('sawtooth', hz(n), t, 0.13, f, 7); } },
      horn(t, notes, d, v) { for (const n of notes) { const g = env(t, 0.022, v, d, C.horn, 1), f = filt('lowpass', 900, 0.8, g); f.frequency.setValueAtTime(700, t); f.frequency.linearRampToValueAtTime(3300, t + 0.05); f.frequency.setTargetAtTime(1700, t + 0.06, 0.09); for (const c of [-9, 0, 8]) { const o = osc('sawtooth', hz(n), t, d + 0.2, f, c); o.frequency.setValueAtTime(hz(n) * 0.965, t); o.frequency.exponentialRampToValueAtTime(hz(n), t + 0.035); } } },
      lead(t, n, d, v) { const g = env(t, 0.014, v, d, C.lead, 1), f = filt('lowpass', 2500, 0.8, g), a = osc('square', hz(n), t, d + 0.25, f), b = osc('triangle', hz(n), t, d + 0.25, g); if (d > 0.22) { const m = ctx.createGain(); m.gain.setValueAtTime(0, t); m.gain.linearRampToValueAtTime(hz(n) * 0.011, t + 0.25); m.connect(a.frequency); m.connect(b.frequency); osc('sine', 5.6, t, d + 0.25, m); } },
      whistle(t, n, d, v) { const g = env(t, 0.02, v, d, C.lead, 1), o = osc('sine', hz(n), t, d + 0.2, g); o.frequency.setValueAtTime(hz(n) * 0.95, t); o.frequency.exponentialRampToValueAtTime(hz(n), t + 0.05); nz(t, Math.min(0.4, d), filt('bandpass', hz(n) * 2, 6, env(t, 0.02, v * 0.12, d, C.lead))); },
      zing(t, n, d, v) { const g = pluck(t, v, d, C.lead), f = filt('lowpass', 3200, 1, g); osc('sawtooth', hz(n), t, d, f, 5); osc('sawtooth', hz(n), t, d, f, -5); },
    };
  }
  const step = n => 60 / BPM[n - 1] / 4, length = n => BARS * 16 * step(n);
  function play(ctx, dest, n, solo) {
    n = Math.max(1, Math.min(5, n)); const B = band(ctx, dest, solo), s = step(n), k = KEY[n - 1], duel = n === 5, prog = duel ? DUEL : PROG, sw = duel ? 0.1 : n >= 4 ? 0.06 : 0.14, T = (b, i) => (b * 16 + i + (i % 2 ? sw * 2 : 0)) * s, hum = () => 0.92 + rnd() * 0.16;
    for (let b = 0; b < BARS; b++) {
      const c = prog[b], ch = CH[c].map(q => q + k), r = ROOT[c] + k, last = b === 7, half = b === 3 || last;
      if (duel) {      // tiptoe: finger clicks, wood blocks, plucked strings
        B.kick(T(b, 0), 0.7); if (b % 2) B.kick(T(b, 10), 0.5); for (const i of [4, 12]) B.clap(T(b, i), 0.42); for (let i = 0; i < 16; i += 2) B.hat(T(b, i), i % 4 ? 0.2 : 0.1); for (const i of [0, 3, 6, 10, 12]) B.block(T(b, i), 0.42 * hum(), i % 4 === 0);
        for (const [i, d, l] of SNEAK) B.bass(T(b, i), r + d + (r < 43 ? 12 : 0), l * s * 1.1, 0.8); for (const i of [6, 14]) B.clav(T(b, i), ch, 0.35); if (half) B.horn(T(b, 12), ch.map(q => q + 12).slice(0, 3), 3.4 * s, 0.24); if (last) for (let i = 8; i < 16; i++) B.snare(T(b, i), 0.12 + (i - 8) * 0.05);
        continue;
      }
      const KK = n >= 4 ? [0, 4, 8, 12] : b % 2 ? [0, 7, 10] : [0, 3, 10]; for (const i of KK) if (!(last && i > 11)) B.kick(T(b, i), i ? 0.78 : 0.95); for (const i of [4, 12]) { B.snare(T(b, i), 0.62); if (n >= 3) B.clap(T(b, i), 0.3); } if (n >= 2) for (const i of [7, 9]) B.snare(T(b, i), 0.1 * hum()); if (last) for (const [i, v] of [[10, 0.35], [13, 0.4], [14, 0.5], [15, 0.6]]) B.snare(T(b, i), v);
      for (let i = 0; i < 16; i++) { if (n === 1 && i % 2) continue; if (i === 14 && half) { B.hat(T(b, i), 0.42, 1); continue; } B.hat(T(b, i), (i % 4 === 2 ? 0.42 : i % 2 ? 0.13 : 0.24) * hum(), n >= 4 && i % 4 === 2); } if (n >= 2) for (let i = 0; i < 16; i += 2) B.shake(T(b, i), i % 4 ? 0.4 : 0.2); if (n >= 4) for (const i of [0, 4, 6, 10, 12]) B.bell(T(b, i), 0.3);
      for (const [i, d, l] of (half ? WALKUP : BASS)) B.bass(T(b, i), r + (c === 'F' && d === 10 ? 9 : d), l * s * 0.92, 0.85 * hum());
      for (const [i, l] of (b % 2 ? [[2, 2], [7, 1], [10, 3]] : [[0, 3], [6, 1], [11, 3]])) B.keys(T(b, i), ch, l * s, 0.3 * hum()); if (n >= 2) for (const i of [1, 4, 5, 9, 12, 15]) B.clav(T(b, i), i % 4 ? [ch[1] + 12, ch[3] + 12] : [ch[0] + 12, ch[2] + 12], 0.34 * hum());
      if (n >= 3) { const h = ch.slice(1).map(q => q + 12); if (b % 2) { B.horn(T(b, 10), h, s * 0.9, 0.26); B.horn(T(b, 12), h, s * 2.6, 0.3); } if (last) B.horn(T(b, 6), h, s, 0.26); }
    }
    for (const [b, i, q, l] of (duel ? CREEP : TUNE)) { const t = T(b, i), d = l * s * 0.88, v = 0.5; if (duel) B.zing(t, q + k, Math.max(0.16, l * s * 1.6), 0.42); else if (n === 1) B.whistle(t, q + k + 12, d, 0.5); else if (n === 2) B.lead(t, q + k, d, v * 0.62); else { B.horn(t, [q + k], d, 0.42); B.lead(t, q + k + (n >= 4 ? 12 : 0), d, 0.2); } }
    return length(n);
  }
  function win(ctx, dest, t0, solo) { const B = band(ctx, dest, solo), s = 0.105; for (const [i, n, l] of [[0, [69, 64, 60], 1], [2, [69, 64, 60], 1], [3, [69, 64, 60], 1], [4, [72, 67, 64], 2], [7, [71, 67, 62], 2], [10, [74, 69, 66], 2], [13, [76, 72, 67, 60], 9]]) { const t = t0 + i * s; B.horn(t, n, l * s * 0.9, 0.34); B.kick(t, 0.8); if (l > 1) B.snare(t, 0.45); B.bass(t, [48, 48, 48, 48, 43, 50, 48][[0, 2, 3, 4, 7, 10, 13].indexOf(i)], l * s * 0.8, 0.8); } for (let i = 0; i < 9; i++) B.hat(t0 + (13 + i) * s, 0.3 - i * 0.025, i === 0); }
  // one part of one stop, with room for its echo; record.py mixes the parts and folds the echo over the start (stop 0 is the winner's fanfare)
  async function part(n, solo, sr) { const L = n ? length(n) : 3.1, O = new OfflineAudioContext(2, Math.round((L + 0.9) * sr), sr); if (n) play(O, O.destination, n, solo); else win(O, O.destination, 0.01, solo); const r = await O.startRendering(); return [r.getChannelData(0), r.getChannelData(1), Math.round(L * sr)]; }
  root.SEATBAND = { play, win, part, length, BPM };
})(window);
