# Handoff from the town / Fake Gus chat, 25 Dec 2026
## Live already
- `/` is the town (public/town.html), `/games` the old menu, `/town` the same page as `/`. Source: town-src/ (city.js, wear.js, bridge.js, build.py). Built with LIVE=1; paths at the top of build.py point at a build machine and need changing.
- First visit: card, Play now -> Crosses the Street -> town after 5 s. End cards on the direct game pages have a "Gus's town" button (`townOffer` script).
- Stats page: "Did the town help?", "Gus's town" and "Fake Gus" tables.
- Fake Gus: `/fake`, rules in fake/core.js, rooms in fake/rooms.js (WebSocket at /fake/ws, needs the `ws` package), page source fake/src/client.js, built by fake/src/build.py. fake.html carries noindex.
## Not built: the new opening
See the plan in the message to the main chat, and minute.md, portals.md, concept.md, doors.txt, chatgpt.md here.
## Known problems
- Race (race.js): a friend room starts by itself after 90 s, a late friend lands in a different room; Race again after a friend race joins the public queue; if the sender leaves, nobody becomes host. Found by reading the code and one local test.
- Fake Gus: where a network blocks WebSockets it says "Reconnecting" for a while and only then gives up. It should offer practice sooner.
- Next day after playing only one game: no welcome or puzzle card, only "Tap anywhere and Gus walks there."
- Direct links open on a rules card; a keychain pop-up can cover the score and buttons after game over.
- town-<game>.html are copies: after changing a game page, rebuild the town copies.
## Not tested
Real phones, Instagram's browser, Fake Gus with real people.
## Tests
fake/src/party.py (four phones, needs a local server and Postgres), practice.py, sim.js, soak.js; town-src/regress.py; handoff/tests/. Some have fixed local paths and ports.
## Scheduled tasks
None were set up in this chat.
