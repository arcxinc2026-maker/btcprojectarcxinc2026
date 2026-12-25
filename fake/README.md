# Fake Gus (/fake)
Live party game, 2 to 8 friends in a room by link; practice against the computer in the page.
- `core.js` the rules (used by the server and the page), `rooms.js` WebSocket rooms at /fake/ws, attached in server.js.
- `src/client.js` + `src/build.py` make `public/fake.html` (LIVE=1) or the private test copy.
- `src/fairground_patch.py` puts the Fake Gus tent in the fairground (replaces the "More live games" tent). Its edits belong in `town-src/city.js` and in HOMEPG.art in index.html. The page talks to the town by itself, so it needs no bridge.js.
Not merged into the live branch yet.
