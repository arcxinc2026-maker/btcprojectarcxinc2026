// What's Gus Up To? — serves the game and keeps players' results and the daily board.
const http = require('http'), fs = require('fs'), path = require('path'), crypto = require('crypto'), zlib = require('zlib');
const { Pool } = require('pg');
const pool = new Pool({ connectionString: process.env.DATABASE_URL, ssl: process.env.DATABASE_URL && !/localhost|127\.0\.0\.1/.test(process.env.DATABASE_URL) ? { rejectUnauthorized: false } : false, max: 10, idleTimeoutMillis: 30000, connectionTimeoutMillis: 5000, statement_timeout: 8000 });
pool.on('error', e => console.error('db', e.message));   // a dropped connection must not take the site down
process.on('unhandledRejection', e => console.error(e));
const PUB = path.join(__dirname, 'public');

async function migrate() {
  await pool.query(`create table if not exists players (id text primary key, secret_hash text not null, name text, created timestamptz default now());
    create table if not exists results (player text not null, key text not null, kind text not null, seed text not null, ms integer not null, found smallint not null, wrong smallint not null default 0, hints smallint not null default 0, at bigint not null, primary key (player, key));
    create table if not exists scores (seed text not null, player text not null, ms integer not null, found smallint not null, wrong smallint, hints smallint, splits jsonb, steps jsonb, at bigint not null, primary key (seed, player));
    create index if not exists scores_seed on scores (seed, found desc, ms);`);
}
const hash = s => crypto.createHash('sha256').update(s).digest('hex');
// everyone gets a nickname of their own, so nobody has to type a name to be on the board
const NICK_A = ['Nosy', 'Curious', 'Sharp-Eyed', 'Peeking', 'Watchful', 'Sneaky', 'Eagle-Eyed', 'Quiet', 'Clever', 'Keen', 'Snooping', 'Night-Owl', 'Early-Bird', 'Patient', 'Lucky', 'Speedy'];
const NICK_B = ['Neighbour', 'Window Watcher', 'Doorman', 'Concierge', 'Tenant', 'Lodger', 'Lookout', 'Snoop', 'Detective', 'Landlady', 'Porter', 'Upstairs', 'Downstairs', 'Super', 'Postie', 'Visitor'];
const nick = id => { const h = hash('nick:' + id); return NICK_A[parseInt(h.slice(0, 2), 16) % 16] + ' ' + NICK_B[parseInt(h.slice(2, 4), 16) % 16] + ' ' + (10 + parseInt(h.slice(4, 8), 16) % 90); };
// the weekly board: medal points per day (time limits scale with the day's difficulty, as in the game)
const K = [1.6, 0.75, 1, 1, 1.15, 1.25, 1.4];
const ymd = d => d.toISOString().slice(0, 10).replace(/-/g, '');
const dayOf = s => new Date(Date.UTC(+s.slice(0, 4), +s.slice(4, 6) - 1, +s.slice(6, 8)));
const pointsFor = (s, ms, found) => { if (found < 5) return 0; const k = K[dayOf(s).getUTCDay()]; return ms <= 240000 * k ? 3 : ms <= 420000 * k ? 2 : ms <= 720000 * k ? 1 : 0; };
const weekCache = new Map();
const send = (res, code, body, type) => { res.writeHead(code, { 'content-type': type || 'application/json; charset=utf-8', 'cache-control': 'no-store', 'x-content-type-options': 'nosniff' }); res.end(type ? body : JSON.stringify(body)); };
const readBody = req => new Promise((ok, bad) => { let d = ''; req.on('data', c => { d += c; if (d.length > 20000) { bad(new Error('too big')); req.destroy(); } }); req.on('end', () => { try { ok(d ? JSON.parse(d) : {}); } catch (e) { bad(e); } }); });
const int = (v, lo, hi) => Number.isFinite(v) && v >= lo && v <= hi ? Math.round(v) : null;
const seedOk = s => /^\d{8}$/.test(s);
const nearToday = s => { const now = Date.now(); for (const k of [-1, 0, 1]) { const d = new Date(now + k * 86400000); if (s === d.toISOString().slice(0, 10).replace(/-/g, '')) return true; } return false; };   // any player's local "today"

const boardCache = new Map();                     // the board is read by everyone; 15 s old is fine
const hits = new Map();                           // light rate limit per address
function limited(req, bucket, max) {
  const ip = (req.headers['x-forwarded-for'] || req.socket.remoteAddress || '').split(',')[0].trim(), k = bucket + ip, now = Date.now();
  const h = (hits.get(k) || []).filter(t => now - t < 3600000); h.push(now); hits.set(k, h);
  if (hits.size > 50000) hits.clear();
  return h.length > max;
}
async function who(req) {
  const m = /^([a-f0-9]{16}):([a-f0-9]{32})$/.exec(req.headers['x-player'] || '');
  if (!m) return null;
  const r = await pool.query('select id from players where id = $1 and secret_hash = $2', [m[1], hash(m[2])]);
  return r.rows[0] ? m[1] : null;
}

async function api(req, res, url) {
  const p = url.pathname, method = req.method;
  if (p === '/api/player' && method === 'POST') {
    if (limited(req, 'new', 300)) return send(res, 429, { error: 'slow down' });
    const id = crypto.randomBytes(8).toString('hex'), secret = crypto.randomBytes(16).toString('hex');
    await pool.query('insert into players (id, secret_hash) values ($1, $2)', [id, hash(secret)]);
    return send(res, 200, { id, secret });
  }
  if (p === '/api/board' && method === 'GET') {
    const seed = url.searchParams.get('seed') || '';
    if (!seedOk(seed)) return send(res, 400, { error: 'seed' });
    const c = boardCache.get(seed);
    if (c && Date.now() - c.at < 15000) return send(res, 200, c.body);
    const r = await pool.query('select s.player as id, s.ms, s.found, p.name from scores s join players p on p.id = s.player where s.seed = $1 order by s.found desc, s.ms asc limit 200', [seed]);
    for (const row of r.rows) row.name = row.name || nick(row.id);
    if (boardCache.size > 500) boardCache.clear();
    boardCache.set(seed, { at: Date.now(), body: { rows: r.rows } });
    return send(res, 200, { rows: r.rows });
  }
  const me = await who(req);
  if (p === '/api/me' && method === 'GET') {
    if (!me) return send(res, 401, { error: 'who' });
    const r = await pool.query('select name from players where id = $1', [me]);
    return send(res, 200, { id: me, name: (r.rows[0] && r.rows[0].name) || nick(me) });
  }
  if (!me) return send(res, 401, { error: 'who' });
  if (limited(req, 'w', 3000)) return send(res, 429, { error: 'slow down' });
  if (p === '/api/name' && method === 'PUT') {
    const b = await readBody(req), name = String(b.name || '').replace(/[\u0000-\u001f<>]/g, '').trim().slice(0, 24);
    if (!name) return send(res, 400, { error: 'name' });
    await pool.query('update players set name = $2 where id = $1', [me, name]);
    return send(res, 200, { name });
  }
  if (p === '/api/results' && method === 'GET') {
    const r = await pool.query('select key, kind, seed, ms, found, wrong, hints, at from results where player = $1 order by seed desc limit 800', [me]);
    return send(res, 200, { rows: r.rows });
  }
  let m;
  if ((m = /^\/api\/results\/(daily|archive)-(\d{8})$/.exec(p)) && method === 'PUT') {
    const b = await readBody(req), ms = int(b.ms, 0, 864e5), found = int(b.found, 0, 5);
    if (ms === null || found === null) return send(res, 400, { error: 'values' });
    const vals = [me, m[1] + '-' + m[2], m[1], m[2], ms, found, int(b.wrong, 0, 999) || 0, int(b.hints, 0, 99) || 0, int(b.at, 0, 1e14) || Date.now()];
    if (m[1] === 'daily') await pool.query('insert into results values ($1,$2,$3,$4,$5,$6,$7,$8,$9) on conflict (player, key) do nothing', vals);   // a day's own result never changes
    else await pool.query(`insert into results values ($1,$2,$3,$4,$5,$6,$7,$8,$9) on conflict (player, key) do update set ms = excluded.ms, found = excluded.found, wrong = excluded.wrong, hints = excluded.hints, at = excluded.at
      where excluded.found > results.found or (excluded.found = results.found and excluded.ms < results.ms)`, vals);
    return send(res, 200, { ok: true });
  }
  if ((m = /^\/api\/results\/secret-(\d{8})-([0-9])$/.exec(p)) && method === 'PUT') {      // a solved secret puzzle from Explore Mode
    const b = await readBody(req), ms = int(b.ms, 0, 864e5), which = int(b.found, 0, 9);
    if (ms === null || which === null) return send(res, 400, { error: 'values' });
    await pool.query('insert into results values ($1,$2,$3,$4,$5,$6,0,0,$7) on conflict (player, key) do nothing',
      [me, 'secret-' + m[1] + '-' + m[2], 'secret', m[1], ms, which, int(b.at, 0, 1e14) || Date.now()]);
    return send(res, 200, { ok: true });
  }
  if (p === '/api/week' && method === 'GET') {
    const seed = url.searchParams.get('seed') || ''; if (!seedOk(seed) || !nearToday(seed)) return send(res, 400, { error: 'seed' });
    const c = weekCache.get(seed); if (c && Date.now() - c.at < 60000) return send(res, 200, c.body);
    const end = dayOf(seed), back = (end.getUTCDay() + 6) % 7, seeds = [];             // Monday up to the given day
    for (let i = back; i >= 0; i--) seeds.push(ymd(new Date(end.getTime() - i * 864e5)));
    const r = await pool.query('select s.player, s.seed, s.ms, s.found, p.name from scores s join players p on p.id = s.player where s.seed = any($1)', [seeds]);
    const by = new Map();
    for (const x of r.rows) { const e = by.get(x.player) || { id: x.player, name: x.name || nick(x.player), pts: 0, days: 0, ms: 0 }; e.pts += pointsFor(x.seed, x.ms, x.found); e.days++; e.ms += x.ms; by.set(x.player, e); }
    const rows = [...by.values()].map(e => ({ ...e, pts: e.pts + (e.days >= 7 ? 3 : 0) })).sort((a, b) => b.pts - a.pts || b.days - a.days || a.ms - b.ms).slice(0, 300).map(({ ms, ...e }) => e);
    const body = { from: seeds[0], to: seed, rows }; if (weekCache.size > 50) weekCache.clear(); weekCache.set(seed, { at: Date.now(), body });
    return send(res, 200, body);
  }
  if ((m = /^\/api\/board\/(\d{8})$/.exec(p)) && method === 'POST') {
    if (!nearToday(m[1])) return send(res, 400, { error: 'only today' });
    const b = await readBody(req), ms = int(b.ms, 20000, 864e5), found = int(b.found, 0, 5);
    if (ms === null || found === null) return send(res, 400, { error: 'values' });
    const arr = (v, n) => Array.isArray(v) ? v.slice(0, n).map(x => int(x, 0, 1e6) || 0) : [];
    await pool.query('insert into scores values ($1,$2,$3,$4,$5,$6,$7,$8,$9) on conflict (seed, player) do nothing',
      [m[1], me, ms, found, int(b.wrong, 0, 999) || 0, int(b.hints, 0, 99) || 0, JSON.stringify(arr(b.splits, 5)), JSON.stringify(arr(b.steps, 5)), Date.now()]);
    boardCache.delete(m[1]); weekCache.clear();
    return send(res, 200, { ok: true });
  }
  return send(res, 404, { error: 'none' });
}

const files = new Map();                          // files are read and compressed once, then served from memory
function fileFor(file) {
  if (files.has(file)) return files.get(file);
  let raw; try { raw = fs.readFileSync(path.join(PUB, file)); } catch (e) { return null; }
  const f = { raw, type: TYPES[path.extname(file)] || 'application/octet-stream', etag: '"' + hash(raw.toString('base64')).slice(0, 16) + '"',
    gz: zlib.gzipSync(raw, { level: 9 }), br: zlib.brotliCompressSync(raw, { params: { [zlib.constants.BROTLI_PARAM_QUALITY]: 11 } }) };
  files.set(file, f); return f;
}
const TYPES = { '.html': 'text/html; charset=utf-8', '.png': 'image/png', '.jpg': 'image/jpeg', '.ico': 'image/x-icon', '.svg': 'image/svg+xml', '.txt': 'text/plain' };
http.createServer(async (req, res) => {
  const url = new URL(req.url, 'http://x');
  try {
    if (url.pathname === '/healthz') return send(res, 200, { ok: true });
    if (url.pathname.startsWith('/api/')) { if (!ready) return send(res, 503, { error: 'starting' }); return await api(req, res, url); }
    if (req.method !== 'GET' && req.method !== 'HEAD') return send(res, 405, { error: 'method' });
    const file = url.pathname === '/' ? 'index.html' : url.pathname.slice(1);
    if (!/^[a-z0-9_.-]+$/i.test(file)) return send(res, 404, 'Not found', 'text/plain');
    const f = fileFor(file);
    if (!f) return send(res, 404, 'Not found', 'text/plain');
    if (req.headers['if-none-match'] === f.etag) { res.writeHead(304, { etag: f.etag }); return res.end(); }
    const ae = req.headers['accept-encoding'] || '', enc = /\bbr\b/.test(ae) ? 'br' : /\bgzip\b/.test(ae) ? 'gzip' : null;
    const h = { 'content-type': f.type, 'cache-control': file === 'index.html' ? 'no-cache' : 'public, max-age=86400', 'x-content-type-options': 'nosniff', etag: f.etag, vary: 'accept-encoding' };
    if (enc) h['content-encoding'] = enc;
    res.writeHead(200, h);
    res.end(req.method === 'HEAD' ? undefined : enc === 'br' ? f.br : enc === 'gzip' ? f.gz : f.raw);
  } catch (e) { console.error(e); send(res, 500, { error: 'server' }); }
}).listen(process.env.PORT || 3000, () => console.log('listening'));
let ready = false;
(async function boot() {                          // the database can still be starting when the server comes up
  for (let i = 0; !ready; i++) {
    try { await migrate(); ready = true; console.log('db ready'); }
    catch (e) { console.error('db not ready yet:', e.message); await new Promise(r => setTimeout(r, Math.min(30000, 2000 * (i + 1)))); }
  }
})();
