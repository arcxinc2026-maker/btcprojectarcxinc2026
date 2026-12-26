/* Gus Races for the Bus: live races for up to four. The server keeps the rooms; each phone runs its own Gus and reports where he is.
   Empty seats are filled by bots, clearly named as bots, so a race always starts. */
'use strict';
const L = 14000, VMIN = 260, VMAX = 430, RAMP = 6, STUMBLE = 0.8, SLOW = 110;
const mb = a => () => { a |= 0; a = (a + 0x6D2B79F5) | 0; let t = Math.imul(a ^ (a >>> 15), 1 | a); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
function track(seed) {                       // the same street for everybody in the room
  const r = mb(seed), ob = []; let x = 700;
  while (x < L - 500) { ob.push(x); x += r() < 0.18 ? 240 + r() * 40 : 380 + r() * 420; }
  return ob;
}
const BOTS = ['Robo Rita', 'Bot Bernie', 'Robo Ray', 'Bolt the Bot', 'Botty Sue', 'Clank'];
const rooms = new Map();
let seq = 1;
const code4 = () => { const A = 'ABCDEFGHJKMNPQRSTUVWXYZ23456789'; let s = ''; for (let i = 0; i < 4; i++) s += A[(Math.random() * A.length) | 0]; return s; };
function makeRoom(priv) {
  const id = 'r' + (seq++) + Math.random().toString(36).slice(2, 6), seed = (Math.random() * 1e9) | 0;
  const room = { id, seed, ob: track(seed), created: Date.now(), startAt: priv ? 0 : Date.now() + 5000, code: priv ? code4() : null, host: null, players: [], done: 0, firstFin: 0 };
  rooms.set(id, room); return room;
}
function fillBots(room) {
  const used = new Set(room.players.map(p => p.name)), fits = ['everyday', 'breton', 'raincoat', 'gardener', 'summer', 'artist'];
  while (room.players.length < 4) { const name = BOTS.find(b => !used.has(b)) || 'Bot'; used.add(name);
    room.players.push({ pid: 'b' + Math.random().toString(36).slice(2, 8), name, fit: fits[(Math.random() * fits.length) | 0], bot: 1, skill: 0.78 + Math.random() * 0.14, pace: 0.97 + Math.random() * 0.06, slack: 250 + Math.random() * 300, x: 0, m: 0, st: 0, fin: 0, next: 0, seen: Date.now() }); }
}
function stepBot(room, p, dt, now) {
  if (p.fin) return;
  const hx = Math.max(0, ...room.players.filter(q => !q.bot && !q.gone).map(q => q.x)), gap = hx - p.x;   // >0: the bot is behind the leading human
  const top = VMAX * (p.pace || 1) * (gap < -p.slack ? 1 - 0.35 * Math.min(1, (-gap - p.slack) / 800) : gap > 150 ? 1 + 0.1 * Math.min(1, (gap - 150) / 800) : 1);      // bots ease off when far ahead and push when behind, so races stay close
  if (p.st > 0) { p.st -= dt; p.x += SLOW * dt; } else { p.m = Math.min(1, p.m + dt / RAMP); p.x += (VMIN + (top - VMIN) * p.m) * dt; }
  while (p.next < room.ob.length && room.ob[p.next] < p.x) { if (Math.random() > p.skill) { p.st = STUMBLE; p.m *= 0.5; } p.next++; }
  if (p.x >= L) { p.x = L; p.fin = now - room.startAt; }
}
setInterval(() => {                           // bots run, rooms end, old rooms go
  const now = Date.now();
  for (const room of rooms.values()) {
    if (now - room.created > 10 * 60000) { rooms.delete(room.id); continue; }
    if (room.code && !room.startAt && now - room.created > 90000) room.startAt = now + 3000;
    if (!room.startAt) continue;
    if (now >= room.startAt - 2500 && room.players.length < 4 && !room.filled) { room.filled = 1; fillBots(room); }      // bots line up during the countdown
    if (now < room.startAt) continue;
    for (const p of room.players) { if (p.bot) stepBot(room, p, 0.1, now); else if (!p.fin && now - p.seen > 6000) p.gone = 1; }
    const fins = room.players.filter(p => p.fin); if (fins.length && !room.firstFin) room.firstFin = now;
    if (!room.done && (room.players.every(p => p.fin || p.gone || p.bot) && room.players.some(p => !p.bot && p.fin) || (room.firstFin && now - room.firstFin > 25000) || now - room.startAt > 120000)) room.done = now;
  }
}, 100);
const snap = (room, me) => ({ now: Date.now(), room: room.id, code: room.code, host: room.host === me, startAt: room.startAt, done: room.done ? 1 : 0, L, seed: room.seed,
  players: room.players.map(p => ({ id: p.pid, name: p.name, fit: p.fit, bot: p.bot ? 1 : 0, x: Math.round(p.x), y: Math.round(p.y || 0), st: p.st > 0 ? 1 : 0, fin: p.fin || 0, gone: p.gone ? 1 : 0, me: p.pid === me ? 1 : 0 })) });
const body = req => new Promise(res => { let b = ''; req.on('data', d => { b += d; if (b.length > 2000) req.destroy(); }); req.on('end', () => { try { res(JSON.parse(b || '{}')); } catch (e) { res({}); } }); req.on('error', () => res({})); });

async function handle(req, res, p, send, nameOf) {
  if (p === '/api/race/now' && req.method === 'GET') { const now = Date.now(); let racing = 0, waiting = 0; for (const r of rooms.values()) for (const q of r.players) if (!q.bot && !q.gone && now - q.seen < 15000) { if (r.startAt && now >= r.startAt && !r.done) racing++; else if (!r.done) waiting++; } send(res, 200, { racing, waiting }); return true; }
  if (!p.startsWith('/api/race/') || req.method !== 'POST') return false;
  const b = await body(req), now = Date.now();
  if (p === '/api/race/join') {
    const name = String((await nameOf(req)) || 'Guest').slice(0, 24), fit = /^[a-z]{2,14}$/.test(b.fit || '') ? b.fit : 'everyday';
    let room = null;
    if (b.code) { const c = String(b.code).toUpperCase().slice(0, 4); room = [...rooms.values()].find(r => r.code === c && !r.startAt && r.players.length < 4); if (!room) { room = makeRoom(true); if (/^[A-Z0-9]{4}$/.test(c) && ![...rooms.values()].some(r => r.code === c && r !== room)) room.code = c; } }
    else if (b.friend) room = makeRoom(true);
    else { room = [...rooms.values()].find(r => !r.code && r.startAt - now > 2500 && r.players.length < 4) || makeRoom(false); }
    const pid = 'h' + Math.random().toString(36).slice(2, 10);
    room.players.push({ pid, name, fit, x: 0, y: 0, st: 0, fin: 0, seen: now, last: now });
    if (!room.host) room.host = pid;
    if (!room.code && room.players.length >= 4) room.startAt = Math.min(room.startAt, now + 2500);
    send(res, 200, Object.assign({ pid }, snap(room, pid))); return true;
  }
  const room = rooms.get(String(b.room || '')), me = room && room.players.find(q => q.pid === b.pid);
  if (!room || !me) { send(res, 404, { error: 'room' }); return true; }
  if (p === '/api/race/start') { if (room.host === me.pid && !room.startAt) room.startAt = now + 3000; send(res, 200, snap(room, me.pid)); return true; }
  if (p === '/api/race/tick') {
    me.seen = now; me.gone = 0;
    if (room.startAt && now >= room.startAt && !me.fin) {
      const x = +b.x || 0, dt = Math.max(0.05, (now - me.last) / 1000), max = me.x + VMAX * dt * 1.25 + 60;      // no faster than a Gus can run
      me.x = Math.max(me.x, Math.min(x, max, L)); me.y = Math.max(0, Math.min(200, +b.y || 0)); me.st = b.st ? 1 : 0;
      if (me.x >= L) { const srv = now - room.startAt, cf = +b.f || 0; me.fin = cf > 0 ? Math.min(srv, Math.max(cf, srv - 600, 33500)) : srv; }      // the phone's own finish time, within reason
    }
    me.last = now; send(res, 200, snap(room, me.pid)); return true;
  }
  send(res, 404, { error: 'race' }); return true;
}
module.exports = { handle, rooms };
