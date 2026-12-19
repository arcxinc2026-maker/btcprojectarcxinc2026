# What's Gus Up To?

The daily seek-and-find game at whatsgusupto.com. `server.js` serves `public/index.html` and keeps saved results and the daily board in Postgres (`DATABASE_URL`).

## Growth tracking (added 19 Dec 2026)

Objective: know how many outside people start, finish, share and come back, and where they came from.

- `/stats?key=STATS_KEY` (private) shows per day: visitors, new players, daily started, daily finished, came back, shared, and visitor sources.
- `POST /api/event/start` and `POST /api/event/share` (signed-in player only) add one to the day's count in the `events` table. The game page calls them from `ping()` when a ranked run begins and when "Challenge a friend" is tapped.
- The shared result link is `https://whatsgusupto.com/?utm_source=share#vs-...`, so arrivals from a share show as source `share`. Any link we place elsewhere should carry its own `?utm_source=NAME` (for example `playlin`, `reddit`).
- If `public/index.html` is replaced from another source, keep `ping()`, its two calls and the `?utm_source=share` in `shareText()`.
