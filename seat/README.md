# Last Seat (side branch, not live, waiting for the owner's yes)
Musical chairs on the subway. 1 to 8 players, bots marked and filling spare places.
- Page: `/seat` (`public/seat.html`, built by `seat/src/build.py`; edit `seat/src/client.js` and `seat/core.js`, not the built page). `/seat#go` starts straight away, `/seat?r=CODE` joins friends.
- Live rooms: `seat/rooms.js` at `/seat/ws`. `fake/rooms.js` now ignores `/seat/` connections; without that line it refuses them.
- `server.js`: route, page list, event names, live rooms, and a Last Seat table on the stats page.
- Town: uses the same glue as Fake Gus (`CITY.ready`, `finished`, `leave`), wears `gus-cross-fit`, pays into `gus-cross-coins` (30 slices a day at most).
- Still to do in the main chat: fairground tent, front page tile, share image. None are on this branch.
- Checks: `sim.js` (difficulty), `fair.js` (slow connections), `party.py` (several phones). They were written to run from the folder that holds `core.js`.
- Music: `music.js` is the score and instruments, `record.py` records and masters it into `public/seat-0..5.mp3` (0 is the winner's fanfare, 5 the last-chair tune). `server.js` serves `.mp3`.
