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
    create index if not exists scores_seed on scores (seed, found desc, ms);
    create table if not exists visits (day text not null, src text not null, n integer not null default 0, primary key (day, src));
    create table if not exists visitors (day text not null, h text not null, src text not null, primary key (day, h));
    create table if not exists events (day text not null, name text not null, n integer not null default 0, primary key (day, name));
    create table if not exists owners (player text primary key);
    create table if not exists arcade (game text not null, player text not null, best integer not null, at bigint not null, primary key (game, player));
    create index if not exists arcade_best on arcade (game, best desc);
    create table if not exists plays (day text not null, game text not null, player text not null, first bigint not null, primary key (day, game, player));
    create table if not exists saves (code text primary key, player text unique not null, data text not null, at bigint not null);
    create table if not exists purchases (session text primary key, player text not null, item text not null, amount integer not null, live boolean not null, at bigint not null);`);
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
// traffic: counts of game page loads by day and source. No IPs are kept: a visitor is a salted one-way hash that changes every day.
const nyDay = () => new Date().toLocaleDateString('en-CA', { timeZone: 'America/New_York' }).replace(/-/g, '');
const BOT = /bot|crawl|spider|slurp|preview|facebookexternalhit|embedly|whatsapp|curl|wget|python|headless|monitor|render/i;
function sourceOf(req, url) {
  const ua = req.headers['user-agent'] || '', ref = req.headers['referer'] || '', utm = (url.searchParams.get('utm_source') || '').toLowerCase();
  if (utm) return utm.slice(0, 20);
  const sp = (url.searchParams.get('src') || '').toLowerCase().replace(/[^a-z0-9_-]/g, ''); if (sp) return sp.slice(0, 20);   // short tags for our own links, e.g. ?src=bio
  if (/Instagram/.test(ua) || /instagram\.com/.test(ref)) return 'instagram';
  if (/FBAN|FBAV/.test(ua) || /facebook\.com/.test(ref)) return 'facebook';
  if (/musical_ly|TikTok|BytedanceWebview/i.test(ua) || /tiktok\.com/.test(ref)) return 'tiktok';
  if (/google\./.test(ref)) return 'google';
  if (/whatsgusupto\.com/.test(ref)) return 'internal';
  if (ref) { try { return new URL(ref).hostname.replace(/^www\./, '').slice(0, 30); } catch (e) { return 'other'; } }
  return 'direct';
}
const isOwner = req => /(?:^|;\s*)gus_me=1(?:;|$)/.test(req.headers.cookie || '');
const ownerSeen = new Set();
function markOwner(id) { if (!id || ownerSeen.has(id)) return; ownerSeen.add(id); pool.query('insert into owners values ($1) on conflict do nothing', [id]).catch(() => {}); }
const SALT = hash('visitors:' + (process.env.DATABASE_URL || crypto.randomBytes(16).toString('hex')));   // stable across restarts, never stored
function countVisit(req, url) {
  if (!ready || isOwner(req)) return; const ua = req.headers['user-agent'] || ''; if (!ua || BOT.test(ua)) return;
  const day = nyDay(), src = sourceOf(req, url), ip = String(req.headers['x-forwarded-for'] || req.socket.remoteAddress || '').split(',')[0].trim();
  const h = hash(SALT + day + ip + ua).slice(0, 16);
  pool.query('insert into visits values ($1,$2,1) on conflict (day, src) do update set n = visits.n + 1', [day, src]).catch(() => {});
  pool.query('insert into visitors values ($1,$2,$3) on conflict do nothing', [day, h, src]).catch(() => {});
}
async function statsPage(res, req, key) {
  const q = async (sql, a) => (await pool.query(sql, a)).rows;
  const since = new Date(Date.now() - 20 * 864e5).toLocaleDateString('en-CA', { timeZone: 'America/New_York' }).replace(/-/g, '');
  const [views, uniq, srcs, newp, daily, past, secret, evs, back, backAll, own, city, pls, twn, evy] = await Promise.all([
    q('select day, sum(n)::int as n from visits where day >= $1 group by day', [since]),
    q('select day, count(*)::int n from visitors where day >= $1 group by day', [since]),
    q('select src, count(*)::int n from visitors where day >= $1 group by src order by n desc limit 12', [since]),
    q("select to_char(created at time zone 'America/New_York', 'YYYYMMDD') as day, count(*)::int n from players where id not in (select player from owners) group by 1 having to_char(created at time zone 'America/New_York', 'YYYYMMDD') >= $1", [since]),
    q("select seed as day, count(*)::int n from scores where seed ~ '^[0-9]{8}$' and seed >= $1 and player not in (select player from owners) group by seed", [since]),
    q("select to_char(to_timestamp(r.\"at\" / 1000) at time zone 'America/New_York', 'YYYYMMDD') as day, count(*)::int n from results r where r.kind = 'archive' and r.\"at\" > 0 and r.player not in (select player from owners) group by 1", []),
    q("select seed as day, count(*)::int n from results where kind = 'secret' and seed >= $1 and player not in (select player from owners) group by seed", [since]),
    q('select day, name, n from events where day >= $1', [since]),
    q("select d.day, count(distinct d.player)::int n from (select regexp_replace(seed, '^c', '') as day, player from scores) d where d.day >= $1 and d.player not in (select player from owners) and exists (select 1 from scores o where o.player = d.player and regexp_replace(o.seed, '^c', '') < d.day) group by d.day", [since]),
    q("select count(*)::int n from (select player from scores where player not in (select player from owners) group by player having count(distinct regexp_replace(seed, '^c', '')) >= 2) t", []),
    q('select count(*)::int n from owners', []),
    q("select substr(seed, 2) as day, count(*)::int n from scores where seed like 'c%' and seed >= 'c' || $1 and player not in (select player from owners) group by seed", [since]),
    q('select day, game, count(*)::int n from plays where day >= $1 and player not in (select player from owners) group by day, game', [since]),
    q(`with b as (select day, player, bool_or(game = 'town') as town, (count(*) filter (where game = any($2)))::int as g from plays where day >= $1 and player not in (select player from owners) group by day, player)
      select b.day, b.town, count(*)::int as n, sum(b.g)::int as g, (count(*) filter (where exists (select 1 from plays p where p.player = b.player and p.day = to_char(to_date(b.day, 'YYYYMMDD') + 1, 'YYYYMMDD'))))::int as back from b where b.town or b.g > 0 group by b.day, b.town`, [since, [...ARCADE, 'daily']]),
    q(`with b as (select day, player, (count(*) filter (where game = any($2)))::int as g from plays where day >= $1 and player not in (select player from owners) group by day, player)
      select b.day, count(*)::int as n, (count(*) filter (where b.g > 0))::int as played, (count(*) filter (where exists (select 1 from plays p where p.player = b.player and p.day = to_char(to_date(b.day, 'YYYYMMDD') + 1, 'YYYYMMDD'))))::int as back from b group by b.day`, [since, [...ARCADE, 'daily']])]);   // Gus in the City, kept on the same board table as 'c' + date
  const map = rows => Object.fromEntries(rows.map(r => [r.day, r.n]));
  const V = map(views), U = map(uniq), N = map(newp), D = map(daily), P = map(past), S = map(secret), B = map(back), C = map(city);
  const ev = name => Object.fromEntries(evs.filter(r => r.name === name).map(r => [r.day, r.n])), ST = ev('start'), SH = ev('share'), XR = ev('cross'), BR = ev('stack'), FR = ev('fly'), PR = ev('drop'), RR = ev('run'), VR = ev('pack'), OR = ev('pop'), HR = ev('hoop'), KR = ev('coaster'), SR = ev('sound'), CR = ev('chal'), GR = ev('fake'), GO = ev('fakeroom'), GI = ev('fakeinvite'), SO = ev('shopopen'), SG = ev('shopgo'), AO = ev('adoffer'), AR = ev('adreward');
  const BUY = {}, REV = {}; for (const r of (await pool.query('select at, amount from purchases where live and player not in (select player from owners)')).rows) { const d = new Date(+r.at).toLocaleDateString('en-CA', { timeZone: 'America/New_York' }).replace(/-/g, ''); BUY[d] = (BUY[d] || 0) + 1; REV[d] = (REV[d] || 0) + r.amount; }
  const pg = g => Object.fromEntries(pls.filter(r => r.game === g).map(r => [r.day, r.n])), RS = pg('seen'), RT = pg('tap'), PD = pg('daily'), PA = {}; for (const r of pls) if (ARCADE.has(r.game)) PA[r.day] = (PA[r.day] || 0) + r.n;
  const days = []; for (let i = 0; i < 14; i++) days.push(new Date(Date.now() - i * 864e5).toLocaleDateString('en-CA', { timeZone: 'America/New_York' }).replace(/-/g, ''));
  const esc = t => String(t).replace(/[&<>]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;' })[c]);
  const fmtDay = d => new Date(Date.UTC(+d.slice(0, 4), +d.slice(4, 6) - 1, +d.slice(6, 8))).toLocaleDateString('en-US', { weekday: 'short', month: 'short', day: 'numeric', timeZone: 'UTC' });
  const sum = (o, list) => list.reduce((a, d) => a + (o[d] || 0), 0), wk = days.slice(0, 7);
  const html = `<!doctype html><html><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="robots" content="noindex"><title>Gus traffic</title>
<style>body{font:15px -apple-system,system-ui,sans-serif;background:#f4ead0;color:#151a2e;margin:0;padding:18px;max-width:720px}h1{font-size:24px;margin:0 0 4px}p{margin:4px 0 14px;color:#555}
.k{display:grid;grid-template-columns:repeat(2,1fr);gap:8px;margin-bottom:18px}.k div{border:1.5px solid #151a2e;border-radius:4px;padding:10px;background:#fff8dc}.k b{display:block;font-size:26px}
table{border-collapse:collapse;width:100%;background:#fff8dc;margin-bottom:18px}td,th{border-bottom:1px solid #d9cfb4;padding:7px 6px;text-align:right}td:first-child,th:first-child{text-align:left}th{font-size:12px;text-transform:uppercase;color:#555}</style></head><body>
<h1>What's Gus Up To? traffic</h1><p>Days are New York time. Visitors are counted once per device per day; bots are left out. Updated when you reload.</p>
<p style="background:#fff8dc;border:1.5px solid #151a2e;border-radius:4px;padding:10px;color:#151a2e">${isOwner(req) ? '<b>This device is marked as yours.</b> Your visits and games here are left out.' : '<b>This device isn\u2019t marked as yours yet.</b> <a href="/stats?key=' + encodeURIComponent(key) + '&mine=1">Mark it as mine</a> so your own visits and games don\u2019t count.'}<br>${own[0].n} of your players left out so far. Open this link once on every phone and browser you use, including inside Instagram.</p>
<div class="k"><div><b>${U[days[0]] || 0}</b>visitors today</div><div><b>${sum(U, wk)}</b>visitors, last 7 days</div><div><b>${D[days[0]] || 0} + ${C[days[0]] || 0}</b>finished today: building + city</div><div><b>${sum(N, wk)}</b>new players, last 7 days</div><div><b>${(backAll[0] && backAll[0].n) || 0}</b>players who came back a second day</div><div><b>${sum(SH, wk)}</b>results shared, last 7 days</div></div>
<h2 style="font-size:18px">Real people (counted from Dec 24)</h2><table><tr><th>Day</th><th>Page ran</th><th>Tapped</th><th>Played a daily</th><th>Arcade players</th></tr>
${days.slice(0, 7).map(d => `<tr><td>${fmtDay(d)}</td><td>${RS[d] || 0}</td><td>${RT[d] || 0}</td><td>${PD[d] || 0}</td><td>${PA[d] || 0}</td></tr>`).join('')}</table>
<h2 style="font-size:18px">Money</h2><table><tr><th>Day</th><th>Saw the shop</th><th>Went to checkout</th><th>Bought</th><th>Revenue</th><th>Offered an ad</th><th>Watched an ad</th></tr>
${days.slice(0, 7).map(d => `<tr><td>${fmtDay(d)}</td><td>${SO[d] || 0}</td><td>${SG[d] || 0}</td><td>${BUY[d] || 0}</td><td>$${((REV[d] || 0) / 100).toFixed(2)}</td><td>${AO[d] || 0}</td><td>${AR[d] || 0}</td></tr>`).join('')}</table>
<p>Purchases are counted from Stripe once the player comes back to the site after paying. Ad earnings show in AdSense, not here.</p>
<p>Page ran = a real browser opened the site (bots and link previews don't run it). Tapped = they touched the screen. Players are counted once a day per game; arcade players add up across games.</p>
<h2 style="font-size:18px">Did the town help? (it became the home page Dec 25)</h2><table><tr><th>Day</th><th>Opened the site</th><th>Started a game</th><th>Back next day</th><th>Tapped Play now</th></tr>
${days.slice(0, 10).map(d => { const r = evy.find(x => x.day === d) || { n: 0, played: 0, back: 0 }, pc = v => r.n ? v + ' (' + Math.round(v / r.n * 100) + '%)' : '\u2013'; return `<tr><td>${fmtDay(d)}</td><td>${r.n}</td><td>${pc(r.played)}</td><td>${d === days[0] ? 'tomorrow' : pc(r.back)}</td><td>${pg('quick')[d] || 0}</td></tr>`; }).join('')}</table>
<h2 style="font-size:18px">Fake Gus</h2><table><tr><th>Day</th><th>Games begun (each player, and practice)</th><th>Friend rooms opened</th><th>Invites sent</th></tr>${days.slice(0, 7).map(d => `<tr><td>${fmtDay(d)}</td><td>${GR[d] || 0}</td><td>${GO[d] || 0}</td><td>${GI[d] || 0}</td></tr>`).join('')}</table>
<h2 style="font-size:18px">Gus's town (from Dec 25)</h2><table><tr><th>Day</th><th>Offered</th><th>Went in</th><th>Bought</th><th>Games each: town / not</th><th>Back next day: town / not</th><th>Want plush / shirt</th></tr>
${days.slice(0, 7).map(d => { const T = twn.find(r => r.day === d && r.town) || { n: 0, g: 0, back: 0 }, O = twn.find(r => r.day === d && !r.town) || { n: 0, g: 0, back: 0 }, av = r => r.n ? (r.g / r.n).toFixed(1) : '\u2013', bk = r => r.n ? r.back + ' of ' + r.n : '\u2013'; return `<tr><td>${fmtDay(d)}</td><td>${pg('townoffer')[d] || 0}</td><td>${T.n}</td><td>${pg('townbuy')[d] || 0}</td><td>${av(T)} / ${av(O)}</td><td>${bk(T)} / ${bk(O)}</td><td>${pg('plush')[d] || 0} / ${pg('shirt')[d] || 0}</td></tr>`; }).join('')}</table>
<p>Different games played per person that day, and how many opened the site again the next day. People who choose the town are often keener players already, so read a gap as a hint, not proof.</p>
<table><tr><th>Day</th><th>Visitors</th><th>Page loads</th><th>New players</th><th>Daily started</th><th>Building finished</th><th>City finished</th><th>Came back</th><th>Shared</th><th>Past puzzles</th><th>Secret puzzles</th><th>Crossing runs</th><th>Tower runs</th><th>Float runs</th><th>Pizza runs</th><th>Bus runs</th><th>Van runs</th><th>Balloon runs</th><th>Hoops runs</th><th>Coaster runs</th><th>Challenges sent</th><th>Sound puzzle runs</th></tr>
${days.map(d => `<tr><td>${fmtDay(d)}</td><td>${U[d] || 0}</td><td>${V[d] || 0}</td><td>${N[d] || 0}</td><td>${ST[d] || 0}</td><td>${D[d] || 0}</td><td>${C[d] || 0}</td><td>${B[d] || 0}</td><td>${SH[d] || 0}</td><td>${P[d] || 0}</td><td>${S[d] || 0}</td><td>${XR[d] || 0}</td><td>${BR[d] || 0}</td><td>${FR[d] || 0}</td><td>${PR[d] || 0}</td><td>${RR[d] || 0}</td><td>${VR[d] || 0}</td><td>${OR[d] || 0}</td><td>${HR[d] || 0}</td><td>${KR[d] || 0}</td><td>${CR[d] || 0}</td><td>${SR[d] || 0}</td></tr>`).join('')}</table>
<table><tr><th>Where visitors came from (last 20 days)</th><th>Visitors</th></tr>${srcs.map(r => `<tr><td>${esc(r.src)}</td><td>${r.n}</td></tr>`).join('') || '<tr><td>No visits counted yet</td><td>0</td></tr>'}</table>
<p>Visitor counting started on Dec 19, so earlier days only show players and puzzles. "Came back" is players who finished that day's puzzle and had finished an earlier one. Starts and shares are counted from Dec 19; a visitor who arrives from a shared result shows as "share" below.</p></body></html>`;
  res.writeHead(200, { 'content-type': 'text/html; charset=utf-8', 'cache-control': 'no-store', 'x-robots-tag': 'noindex' }); res.end(html);
}
const send = (res, code, body, type) => { res.writeHead(code, { 'content-type': type || 'application/json; charset=utf-8', 'cache-control': 'no-store', 'x-content-type-options': 'nosniff' }); res.end(type ? body : JSON.stringify(body)); };
const readBody = (req, max) => new Promise((ok, bad) => { let d = ''; req.on('data', c => { d += c; if (d.length > (max || 20000)) { bad(new Error('too big')); req.destroy(); } }); req.on('end', () => { try { ok(d ? JSON.parse(d) : {}); } catch (e) { bad(e); } }); });
const int = (v, lo, hi) => Number.isFinite(v) && v >= lo && v <= hi ? Math.round(v) : null;
const seedOk = s => /^\d{8}$/.test(s);
const ARCADE = new Set(['cross', 'stack', 'fly', 'drop', 'run', 'pack', 'pop', 'hoop', 'coaster', 'sound']);
const boardOk = s => /^c?\d{8}$/.test(s);          // 'c' + date is the Gus in the City board for that day
const nearToday = s => { const now = Date.now(); for (const k of [-1, 0, 1]) { const d = new Date(now + k * 86400000); if (s === d.toISOString().slice(0, 10).replace(/-/g, '')) return true; } return false; };   // any player's local "today"

// fair play: a score only counts if a run of that game was really begun long enough ago to earn it
const RUNS = new Map();                            // run token -> { p: player, g: game, t: when it began }
const RATE = { cross: [8, 10, 1500], stack: [4, 5, 500], fly: [3, 5, 500], run: [30, 20, 20000], drop: [200, 500, 100000], pack: [300, 500, 50000], pop: [800, 200, 50000], hoop: [4, 4, 3000], coaster: [150, 500, 200000], sound: [0.9, 2, 500] };   // [points a second, head start, ceiling]
const plausible = (g, best, ms) => { const r = RATE[g]; return !!r && ms < 3 * 3600000 && best <= r[2] && best <= r[1] + r[0] * ms / 1000; };   // a score is posted at game over, so a run token is never hours old
const BADNAME = /n[i1!]gg|f[a@]gg?[o0]?t|c[u\*]nt|wh[o0]re|sl[u\*]t|r[a@]pe|nazi|hitler|k[i1]ke|sp[i1]c\b|chink|retard|pedo|f[u\*]ck|sh[i1]t|b[i1]tch|d[i1]ck|c[o0]ck|p[u\*]ssy|penis|vagina|porn|s[e3]x/i;
const boardCache = new Map();                     // the board is read by everyone; 15 s old is fine
const hits = new Map();                           // light rate limit per address
function limited(req, bucket, max, id) {
  const ip = id || (req.headers['x-forwarded-for'] || req.socket.remoteAddress || '').split(',')[0].trim(), k = bucket + ip, now = Date.now();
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

const RACE = require('./race.js');
// ---- the shop: Stripe Checkout, no SDK. STRIPE_KEY is a secret or restricted key (Checkout Sessions: write); STRIPE_API only for local tests
const SHOP = { supporter: { name: 'Gus Supporter Pack', desc: 'A gold suit for Gus, 500 pizza slices and no ads. Thank you for helping make more games!', amount: 299 } };
const STRIPE_KEY = process.env.STRIPE_KEY || '', STRIPE_API = process.env.STRIPE_API || 'https://api.stripe.com';
async function stripe(method, pth, form) {
  const body = form ? new URLSearchParams(form).toString() : undefined;
  const r = await fetch(STRIPE_API + pth, { method, headers: { authorization: 'Bearer ' + STRIPE_KEY, 'content-type': 'application/x-www-form-urlencoded' }, body });
  const j = await r.json(); if (!r.ok) throw new Error((j.error && j.error.message) || 'stripe ' + r.status); return j;
}
const ADS = /^(on|test)$/.test(process.env.ADS || '') ? process.env.ADS : 'off';      // Google reward ads: off until AdSense approves; test shows Google's test ads
const nameOf = async req => { const id = await who(req); if (!id) return null; const r = await pool.query('select name from players where id = $1', [id]); if (r.rows[0] && r.rows[0].name) return r.rows[0].name; const h = parseInt(id.slice(0, 8), 16); return NICK_A[h % NICK_A.length] + ' ' + NICK_B[(h >>> 4) % NICK_B.length]; };
async function api(req, res, url) {
  const p = url.pathname, method = req.method;
  if (p.startsWith('/api/race/') && await RACE.handle(req, res, p, send, nameOf)) return;
  if (p === '/api/player' && method === 'POST') {
    if (limited(req, 'new', 300)) return send(res, 429, { error: 'slow down' });
    const id = crypto.randomBytes(8).toString('hex'), secret = crypto.randomBytes(16).toString('hex');
    await pool.query('insert into players (id, secret_hash) values ($1, $2)', [id, hash(secret)]);
    if (isOwner(req)) markOwner(id);
    return send(res, 200, { id, secret });
  }
  if (p === '/api/board' && method === 'GET') {
    const seed = url.searchParams.get('seed') || '';
    if (!boardOk(seed)) return send(res, 400, { error: 'seed' });
    const c = boardCache.get(seed);
    if (c && Date.now() - c.at < 15000) return send(res, 200, c.body);
    const r = await pool.query('select s.player as id, s.ms, s.found, p.name from scores s join players p on p.id = s.player where s.seed = $1 order by s.found desc, s.ms asc limit 200', [seed]);
    for (const row of r.rows) row.name = row.name && !BADNAME.test(row.name.replace(/[\s._-]/g, '')) ? row.name : nick(row.id);
    if (boardCache.size > 500) boardCache.clear();
    boardCache.set(seed, { at: Date.now(), body: { rows: r.rows } });
    return send(res, 200, { rows: r.rows });
  }
  if (p === '/api/arcade' && method === 'GET') {                                      // Gus's Arcade: all-time best per player
    const game = url.searchParams.get('game') || ''; if (!ARCADE.has(game) && !/^d\d{8}$/.test(game)) return send(res, 400, { error: 'game' });   // 'd' + date: that day's Daily Run
    const c = boardCache.get('a:' + game); if (c && Date.now() - c.at < 15000) return send(res, 200, c.body);
    const r = await pool.query('select a.player as id, a.best, p.name from arcade a join players p on p.id = a.player where a.game = $1 order by a.best desc, a.at asc limit 100', [game]);
    for (const row of r.rows) row.name = row.name && !BADNAME.test(row.name.replace(/[\s._-]/g, '')) ? row.name : nick(row.id);
    const body = { rows: r.rows }; boardCache.set('a:' + game, { at: Date.now(), body }); return send(res, 200, body);
  }
  if (p === '/api/top' && method === 'GET') {                                        // which arcade games people are playing today (and this week, to break ties)
    const c = boardCache.get('top'); if (c && Date.now() - c.at < 60000) return send(res, 200, c.body);
    const today = nyDay(), wk = new Date(Date.now() - 7 * 864e5).toLocaleDateString('en-CA', { timeZone: 'America/New_York' }).replace(/-/g, '');
    const r = await pool.query('select game as name, (count(*) filter (where day = $1))::int as today, count(*)::int as week from plays where day >= $2 and game = any($3) and player not in (select player from owners) group by game', [today, wk, [...ARCADE]]);
    const body = { rows: r.rows }; boardCache.set('top', { at: Date.now(), body }); return send(res, 200, body);
  }
  if (p === '/api/shop' && method === 'GET') return send(res, 200, { on: !!STRIPE_KEY, test: /^(sk|rk)_test_/.test(STRIPE_KEY), items: Object.fromEntries(Object.entries(SHOP).map(([k, v]) => [k, { name: v.name, amount: v.amount }])), ads: ADS });
  let sm;
  if ((sm = /^\/api\/save\/([A-Z2-9]{6})$/.exec(p)) && method === 'GET') {          // bring back progress saved under a code
    if (limited(req, 'restore', 40)) return send(res, 429, { error: 'slow down' });
    const r = await pool.query('select data, at from saves where code = $1', [sm[1]]);
    return r.rows[0] ? send(res, 200, { data: r.rows[0].data, at: +r.rows[0].at }) : send(res, 404, { error: 'code' });
  }
  const me = await who(req);
  if (me && isOwner(req)) markOwner(me);
  if (p === '/api/me' && method === 'GET') {
    if (!me) return send(res, 401, { error: 'who' });
    const r = await pool.query('select name from players where id = $1', [me]);
    return send(res, 200, { id: me, name: (r.rows[0] && r.rows[0].name) || nick(me) });
  }
  if (!me) return send(res, 401, { error: 'who' });
  if (limited(req, 'w', 1500, me)) return send(res, 429, { error: 'slow down' });
  if (p === '/api/shop/checkout' && method === 'POST') {                              // start a Stripe Checkout for one item; the player id rides along so the purchase can be claimed
    if (!STRIPE_KEY) return send(res, 503, { error: 'shop off' });
    let b = {}; try { b = await readBody(req); } catch (e) {}
    const it = SHOP[b.item]; if (!it) return send(res, 400, { error: 'item' });
    if (limited(req, 'buy', 20, me)) return send(res, 429, { error: 'slow down' });
    const host = req.headers.host || 'whatsgusupto.com', base = (/^(localhost|127\.)/.test(host) ? 'http://' : 'https://') + host;
    try {
      const ses = await stripe('POST', '/v1/checkout/sessions', { mode: 'payment', 'line_items[0][quantity]': '1', 'line_items[0][price_data][currency]': 'usd', 'line_items[0][price_data][unit_amount]': String(it.amount),
        'line_items[0][price_data][product_data][name]': it.name, 'line_items[0][price_data][product_data][description]': it.desc, client_reference_id: me, 'metadata[item]': b.item, 'metadata[player]': me,
        success_url: base + '/?paid={CHECKOUT_SESSION_ID}', cancel_url: base + '/?shop=cancel' });
      return send(res, 200, { url: ses.url });
    } catch (e) { console.error('checkout', e.message); return send(res, 502, { error: 'checkout' }); }
  }
  if (p === '/api/shop/claim' && method === 'POST') {                                 // after paying: check with Stripe that it really was paid, by this player, then record it once
    if (!STRIPE_KEY) return send(res, 503, { error: 'shop off' });
    let b = {}; try { b = await readBody(req); } catch (e) {}
    const sid = String(b.session || ''); if (!/^cs_(test|live)_[A-Za-z0-9]{10,200}$/.test(sid)) return send(res, 400, { error: 'session' });
    try {
      const ses = await stripe('GET', '/v1/checkout/sessions/' + sid);
      if (ses.payment_status !== 'paid') return send(res, 402, { error: 'unpaid' });
      if (ses.client_reference_id !== me) return send(res, 403, { error: 'player' });
      const item = (ses.metadata && ses.metadata.item) || ''; if (!SHOP[item]) return send(res, 400, { error: 'item' });
      await pool.query('insert into purchases values ($1,$2,$3,$4,$5,$6) on conflict do nothing', [sid, me, item, ses.amount_total || 0, !!ses.livemode, Date.now()]);
      return send(res, 200, { item });
    } catch (e) { console.error('claim', e.message); return send(res, 502, { error: 'claim' }); }
  }
  if (p === '/api/shop/mine' && method === 'GET') {
    const r = await pool.query('select distinct item from purchases where player = $1', [me]);
    return send(res, 200, { items: r.rows.map(x => x.item) });
  }
  if (p === '/api/save' && method === 'PUT') {                                        // save codes: everything the games keep in this browser, under a short code
    let b; try { b = await readBody(req, 400000); } catch (e) { return send(res, 413, { error: 'too big' }); }
    const data = typeof b.data === 'string' ? b.data : ''; let o = null; try { o = JSON.parse(data); } catch (e) {}
    if (!o || typeof o !== 'object' || Array.isArray(o) || Object.keys(o).some(k => !k.startsWith('gus-') || typeof o[k] !== 'string')) return send(res, 400, { error: 'data' });
    const old = await pool.query('select code from saves where player = $1', [me]);
    if (old.rows[0]) { await pool.query('update saves set data = $2, at = $3 where player = $1', [me, data, Date.now()]); return send(res, 200, { code: old.rows[0].code }); }
    const A = 'ABCDEFGHJKMNPQRSTUVWXYZ23456789';
    for (let i = 0; i < 8; i++) { const code = [...crypto.randomBytes(6)].map(x => A[x % A.length]).join('');
      const r = await pool.query('insert into saves values ($1,$2,$3,$4) on conflict do nothing returning code', [code, me, data, Date.now()]); if (r.rows[0]) return send(res, 200, { code }); }
    return send(res, 500, { error: 'code' });
  }
  if (p === '/api/name' && method === 'PUT') {
    const b = await readBody(req), name = String(b.name || '').replace(/[\u0000-\u001f<>]/g, '').trim().slice(0, 24);
    if (!name || BADNAME.test(name.replace(/[\s._-]/g, ''))) return send(res, 400, { error: 'name' });
    await pool.query('update players set name = $2 where id = $1', [me, name]);
    return send(res, 200, { name });
  }
  if (p === '/api/results' && method === 'GET') {
    const r = await pool.query('select key, kind, seed, ms, found, wrong, hints, at from results where player = $1 order by seed desc limit 800', [me]);
    return send(res, 200, { rows: r.rows });
  }
  let m;
  if ((m = /^\/api\/event\/(start|share|daily|seen|tap|cross|stack|fly|drop|run|pack|pop|hoop|coaster|sound|race|chal|town|townoffer|townbuy|quick|plush|shirt|fake|fakeinvite|shopopen|shopgo|adoffer|adreward)$/.exec(p)) && method === 'POST') {            // growth counts: a ranked run begun, a result shared
    const ev = m[1], game = ev === 'start' || ev === 'daily' ? 'daily' : ev;
    if (ev !== 'share') await pool.query('insert into plays values ($1,$2,$3,$4) on conflict do nothing', [nyDay(), game, me, Date.now()]);
    if (ev !== 'daily' && ev !== 'seen' && ev !== 'tap' && !isOwner(req)) await pool.query('insert into events values ($1,$2,1) on conflict (day, name) do update set n = events.n + 1', [nyDay(), ev]);
    if (ARCADE.has(ev)) { const run = crypto.randomBytes(9).toString('hex'); RUNS.set(run, { p: me, g: ev, t: Date.now() }); if (RUNS.size > 100000) { const old = Date.now() - 6 * 3600000; for (const [k, v] of RUNS) if (v.t < old) RUNS.delete(k); } return send(res, 200, { ok: true, run }); }
    return send(res, 200, { ok: true });
  }
  if ((m = /^\/api\/results\/(daily|archive)-(\d{8})$/.exec(p)) && method === 'PUT') {
    const b = await readBody(req), ms = int(b.ms, 0, 864e5), found = int(b.found, 0, 5);
    if (ms === null || found === null) return send(res, 400, { error: 'values' });
    const vals = [me, m[1] + '-' + m[2], m[1], m[2], ms, found, int(b.wrong, 0, 999) || 0, int(b.hints, 0, 99) || 0, int(b.at, 0, 1e14) || Date.now()];
    if (m[1] === 'daily') await pool.query(`insert into results values ($1,$2,$3,$4,$5,$6,$7,$8,$9) on conflict (player, key) do update set ms = excluded.ms, found = excluded.found, wrong = excluded.wrong, hints = excluded.hints, at = excluded.at
      where results.found = 0 and excluded.found > 0`, vals);   // a day's own result never changes (a run stopped with nothing found didn't count)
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
  if ((m = /^\/api\/board\/(c?\d{8})$/.exec(p)) && method === 'POST') {
    if (!nearToday(m[1].replace(/^c/, ''))) return send(res, 400, { error: 'only today' });
    const b = await readBody(req), ms = int(b.ms, 20000, 864e5), found = int(b.found, 0, 5);
    if (ms === null || found === null) return send(res, 400, { error: 'values' });
    const pl = await pool.query("select min(first)::bigint as f from plays where player = $1 and game = 'daily' and first > $2", [me, Date.now() - 36 * 3600000]);   // the run must have been begun at least that long ago
    const began = pl.rows[0] && pl.rows[0].f ? +pl.rows[0].f : 0;
    if (!began || Date.now() - began < ms - 15000) return send(res, 403, { error: 'run' });
    const arr = (v, n) => Array.isArray(v) ? v.slice(0, n).map(x => int(x, 0, 1e6) || 0) : [];
    await pool.query(`insert into scores values ($1,$2,$3,$4,$5,$6,$7,$8,$9) on conflict (seed, player) do update set ms = excluded.ms, found = excluded.found, wrong = excluded.wrong, hints = excluded.hints, splits = excluded.splits, steps = excluded.steps, at = excluded.at
      where scores.found = 0 and excluded.found > 0`,
      [m[1], me, ms, found, int(b.wrong, 0, 999) || 0, int(b.hints, 0, 99) || 0, JSON.stringify(arr(b.splits, 5)), JSON.stringify(arr(b.steps, 5)), Date.now()]);
    boardCache.delete(m[1]); weekCache.clear();
    return send(res, 200, { ok: true });
  }
  if ((m = /^\/api\/arcade\/([a-z]+|d\d{8})$/.exec(p)) && method === 'POST' && (ARCADE.has(m[1]) || (m[1][0] === 'd' && nearToday(m[1].slice(1))))) {
    const g = m[1][0] === 'd' && /\d/.test(m[1]) ? 'stack' : m[1];          // the Daily Run is a Builds the Building run
    const b = await readBody(req), best = int(b.best, 1, 1000000), run = RUNS.get(String(b.run || ''));
    if (best === null) return send(res, 400, { error: 'values' });
    if (!run || run.p !== me || run.g !== g || !plausible(g, best, Date.now() - run.t)) return send(res, 403, { error: 'run' });
    await pool.query('insert into arcade values ($1,$2,$3,$4) on conflict (game, player) do update set best = excluded.best, at = excluded.at where excluded.best > arcade.best', [m[1], me, best, Date.now()]);
    boardCache.delete('a:' + m[1]);
    return send(res, 200, { ok: true });
  }
  return send(res, 404, { error: 'none' });
}

const files = new Map();                          // files are read and compressed once, then served from memory
function fileFor(file) {
  if (files.has(file)) return files.get(file);
  let raw; try { raw = fs.readFileSync(path.join(PUB, file)); } catch (e) { return null; }
  const f = { raw, type: TYPES[path.extname(file)] || 'application/octet-stream', etag: '"' + hash(raw.toString('base64')).slice(0, 16) + '"',
    gz: /\.woff2$/.test(file) ? null : zlib.gzipSync(raw, { level: 9 }), br: /\.woff2$/.test(file) ? null : zlib.brotliCompressSync(raw, { params: { [zlib.constants.BROTLI_PARAM_QUALITY]: 11 } }) };
  files.set(file, f); return f;
}
const TYPES = { '.woff2': 'font/woff2', '.html': 'text/html; charset=utf-8', '.png': 'image/png', '.jpg': 'image/jpeg', '.ico': 'image/x-icon', '.svg': 'image/svg+xml', '.txt': 'text/plain', '.xml': 'application/xml' };
const web = http.createServer(async (req, res) => {
  const url = new URL(req.url, 'http://x');
  try {
    if (url.pathname === '/healthz') return send(res, 200, { ok: true });
    if (url.pathname.startsWith('/api/')) { if (!ready) return send(res, 503, { error: 'starting' }); return await api(req, res, url); }
    if (url.pathname === '/stats') {                                       // private traffic page: /stats?key=...
      const key = process.env.STATS_KEY || '';
      if (!key || url.searchParams.get('key') !== key || !ready) return send(res, 404, 'Not found', 'text/plain');
      if (url.searchParams.get('mine') === '1') {                           // mark this browser as the owner's for five years
        res.writeHead(302, { 'set-cookie': 'gus_me=1; Path=/; Max-Age=157680000; Secure; SameSite=Lax', location: '/?mine=1' }); return res.end();
      }
      return await statsPage(res, req, key);
    }
    if (req.method !== 'GET' && req.method !== 'HEAD') return send(res, 405, { error: 'method' });
    if (url.pathname === '/manifest.webmanifest') {                                    // Home Screen app: opens the front page; ?r= carries a save code so an iPhone Home Screen copy starts with the player's progress
      const r = /^[A-Z2-9]{6}$/.test(url.searchParams.get('r') || '') ? url.searchParams.get('r') : '';
      return send(res, 200, JSON.stringify({ name: 'What\u2019s Gus Up To?', short_name: 'Gus', start_url: '/?src=home' + (r ? '&r=' + r : ''), scope: '/', display: 'standalone', background_color: '#2B3A55', theme_color: '#2B3A55',
        icons: [{ src: '/gus-icon-180.png', sizes: '180x180', type: 'image/png' }, { src: '/gus-icon-512.png', sizes: '512x512', type: 'image/png', purpose: 'any' }] }), 'application/manifest+json');
    }
    if (url.pathname === '/play' || url.pathname === '/play/') { res.writeHead(302, { location: '/?src=bio', 'cache-control': 'no-store' }); return res.end(); }   // short link for the Instagram bio
    const file = url.pathname === '/games' || url.pathname === '/today' || url.pathname === '/city' ? 'index.html' : url.pathname === '/sound' ? 'sound.html' : url.pathname === '/privacy' ? 'privacy.html' : url.pathname === '/terms' ? 'terms.html' : url.pathname === '/cross' ? 'cross.html' : url.pathname === '/build' || url.pathname === '/daily' ? 'build.html' : url.pathname === '/fly' ? 'fly.html' : url.pathname === '/run' ? 'run.html' : url.pathname === '/pack' ? 'pack.html' : url.pathname === '/pop' ? 'pop.html' : url.pathname === '/hoops' ? 'hoops.html' : url.pathname === '/coaster' ? 'coaster.html' : url.pathname === '/race' ? 'race.html' : url.pathname === '/fake' ? 'fake.html' : url.pathname === '/pizza' ? 'pizza.html' : url.pathname === '/' ? 'front.html' : url.pathname === '/town' ? 'town.html' : url.pathname.slice(1);
    const home = () => { res.writeHead(302, { location: '/', 'cache-control': 'no-store' }); res.end(); };   // a mistyped or mangled link still lands on the game
    if (url.pathname === '/town/') { res.writeHead(301, { location: '/town' + url.search }); return res.end(); }
    if (!/^[a-z0-9_.-]+$/i.test(file)) return home();
    const f = fileFor(file);
    if (!f) { if (/\.(ico|png|svg|woff2|txt|xml)$/i.test(file)) return send(res, 404, 'Not found', 'text/plain'); return home(); }   // a missing icon must not re-send the whole home page
    if ((file === 'index.html' || file === 'cross.html' || file === 'build.html' || file === 'fly.html' || file === 'pizza.html' || file === 'run.html' || file === 'pack.html' || file === 'pop.html' || file === 'hoops.html' || file === 'coaster.html' || file === 'sound.html' || file === 'town.html' || file === 'front.html' || file === 'fake.html') && req.method === 'GET') countVisit(req, url);
    if (req.headers['if-none-match'] === f.etag) { res.writeHead(304, { etag: f.etag }); return res.end(); }
    const ae = req.headers['accept-encoding'] || '', enc = !f.br ? null : /\bbr\b/.test(ae) ? 'br' : /\bgzip\b/.test(ae) ? 'gzip' : null;
    const h = { 'content-type': f.type, 'cache-control': /\.html$/.test(file) ? 'no-cache' : /\.woff2$/.test(file) ? 'public, max-age=31536000, immutable' : 'public, max-age=86400', 'x-content-type-options': 'nosniff', etag: f.etag, vary: 'accept-encoding' };
    if (enc) h['content-encoding'] = enc;
    res.writeHead(200, h);
    res.end(req.method === 'HEAD' ? undefined : enc === 'br' ? f.br : enc === 'gzip' ? f.gz : f.raw);
  } catch (e) { console.error(e); send(res, 500, { error: 'server' }); }
});
try { require('./fake/rooms.js')(web, { bad: BADNAME, count: n => { pool.query('insert into events values ($1,$2,1) on conflict (day, name) do update set n = events.n + 1', [nyDay(), n]).catch(() => {}); } }); } catch (e) { console.error('fake gus rooms are off:', e.message); }      // live rooms for Fake Gus; the rest of the site runs without them
web.listen(process.env.PORT || 3000, () => { console.log('listening'); setTimeout(() => { try { for (const f of fs.readdirSync(PUB)) fileFor(f); console.log('pages ready'); } catch (e) {} }, 50); });   // compress every page once at start, not on the first visitor's request
let ready = false;
(async function boot() {                          // the database can still be starting when the server comes up
  for (let i = 0; !ready; i++) {
    try { await migrate(); ready = true; console.log('db ready'); }
    catch (e) { console.error('db not ready yet:', e.message); await new Promise(r => setTimeout(r, Math.min(30000, 2000 * (i + 1)))); }
  }
})();
