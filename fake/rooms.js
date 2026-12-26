/* Fake Gus: live rooms for friends, over WebSockets. Rooms live in memory only and vanish when everyone has gone. */
const { WebSocketServer } = require('ws'), { Room } = require('./core.js'), crypto = require('crypto');
const LET = 'BCDFGHJKLMNPQRSTVWXZ', MAXROOMS = 200, MAXCONN = 800, PERIP = 24;
module.exports = function attach(server, opt) {
  opt = opt || {}; const rooms = new Map(), ips = new Map(), wss = new WebSocketServer({ noServer: true, maxPayload: 512, perMessageDeflate: false });
  const clean = n => { n = String(n || '').replace(/[^\p{L}\p{N} '.-]/gu, '').replace(/\s+/g, ' ').trim().slice(0, 12); return !n || (opt.bad && opt.bad.test(n.replace(/[\s._'-]/g, ''))) ? 'Player' : n; };
  const put = (ws, m) => { if (ws && ws.readyState === 1 && ws.bufferedAmount < 65536) ws.send(JSON.stringify(m)); };
  const code = () => { for (;;) { const c = Array.from({ length: 4 }, () => LET[crypto.randomInt(LET.length)]).join(''); if (!rooms.has(c)) return c; } };
  server.on('upgrade', (req, sock, head) => {
    if (String(req.url).startsWith('/seat/')) return;      // Last Seat answers its own
    let ok = false; try { const u = new URL(req.url, 'http://x'), o = req.headers.origin; ok = u.pathname === '/fake/ws' && !!o && new URL(o).host === req.headers.host; } catch (e) {}
    const ip = String(req.headers['x-forwarded-for'] || req.socket.remoteAddress || '').split(',')[0].trim();
    if (!ok || wss.clients.size >= MAXCONN || (ips.get(ip) || 0) >= PERIP) { sock.write('HTTP/1.1 403 Forbidden\r\nConnection: close\r\n\r\n'); return sock.destroy(); }
    wss.handleUpgrade(req, sock, head, ws => { ips.set(ip, (ips.get(ip) || 0) + 1); ws.on('close', () => { const n = (ips.get(ip) || 1) - 1; if (n > 0) ips.set(ip, n); else ips.delete(ip); }); open(ws); });
  });
  function open(ws) {
    let room = null, me = null, tokens = 30, last = Date.now(); ws.alive = true; ws.on('pong', () => { ws.alive = true; }); ws.on('error', () => {});
    const wait = setTimeout(() => { if (!room) ws.close(); }, 15000);
    ws.on('message', d => {
      const now = Date.now(); tokens = Math.min(30, tokens + (now - last) * 0.015); last = now; if (--tokens < 0) return ws.close();
      let m; try { m = JSON.parse(d); } catch (e) { return; } if (!m || typeof m !== 'object') return;
      if (!room) {
        if (m.k !== 'join') return; const key = typeof m.key === 'string' && /^[a-z0-9]{12,40}$/i.test(m.key) ? m.key : null; if (!key) return;
        let r; if (m.room) { r = rooms.get(String(m.room).toUpperCase()); if (!r) { put(ws, { k: 'no', why: 'gone' }); return; } }
        else { if (rooms.size >= MAXROOMS) { put(ws, { k: 'no', why: 'busy' }); return; } const c = code(); r = new Room(c, (id, msg) => put(r.socks.get(id), msg)); r.socks = new Map(); r.keys = new Map(); rooms.set(c, r); if (opt.count) opt.count('fakeroom'); }
        let p = r.get(r.keys.get(key)); if (p) { const old = r.socks.get(p.id); if (old && old !== ws) { old.gone = true; put(old, { k: 'no', why: 'elsewhere' }); old.close(); } } else { p = r.add(clean(m.name)); if (!p) { put(ws, { k: 'no', why: 'full' }); return; } r.keys.set(key, p.id); }
        room = r; me = p.id; clearTimeout(wait); r.socks.set(me, ws); r.enter(p); return;
      }
      if (m.k === 'leave') return ws.close(); if (['start', 'lobby', 'go', 'spot'].includes(m.k)) room.msg(me, m);
    });
    ws.on('close', () => { clearTimeout(wait); if (room && !ws.gone && room.socks.get(me) === ws) { room.socks.delete(me); room.drop(me); } });
  }
  let t = Date.now(); const tick = setInterval(() => { const now = Date.now(), dt = Math.min(0.25, (now - t) / 1000); t = now; for (const [c, r] of rooms) { try { if (r.socks.size) r.step(dt); } catch (e) { console.error('fake room', e.message); rooms.delete(c); for (const w of r.socks.values()) w.close(); continue; } if (now - r.touched > (r.socks.size ? 40 : 10) * 60000) { for (const w of r.socks.values()) { put(w, { k: 'no', why: 'gone' }); w.close(); } rooms.delete(c); } } }, 50);
  const beat = setInterval(() => { for (const ws of wss.clients) { if (!ws.alive) { ws.terminate(); continue; } ws.alive = false; ws.ping(); } }, 20000); tick.unref(); beat.unref();
  return { rooms };
};
