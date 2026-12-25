# portals: what grabs a first-time visitor

**Verdict: make the first screen a game already waiting for a tap, in Gus's world. No card, no grid. The town comes second.** Fix two faults in the race's friend link before linking the live games.

## 1. First screen
- Poki tells developers to skip splash, title and level-select screens for newcomers, and to teach with pictures, not text ([guide](https://developers.poki.com/guide/easy-access), undated).
- Cannon Clash has no start menu and lost its intro after playtests. It scored 81% on Poki's conversion test; no "before" figure ([Poki, 11 Nov 2024](https://poki.com/blog/how-we-made-cannon-clash-load-fast-and-boosted-conversion)).
- Stickman Hook: a 29.5 s load kept 50% of clickers, 3.7 s kept 72% ([Poki, 16 May 2026](https://poki.com/blog/what-makes-high-quality-browser-game)). Gus's pages are only about 0.4-0.55 MB, so download size is probably not the leak.

**Do:** on a first visit, replace the "Play now / Just walk around" card with Crosses the Street, live, saying "Tap to hop". Then the town, as now. Point Reels at the game shown in the Reel. I found no test of world-first against game-first; this is my inference.

## 2. Live games at tiny traffic
- CrazyGames wants the first player put straight into a room friends can join at once, and the same group kept together between rounds ([docs](https://docs.crazygames.com/requirements/multiplayer/), undated).
- Club Penguin's co-creator warned that adding rooms makes players meet less ([2012 interview, published 2017](https://theislandersapp.pages.dev/interview/rocketsnail-on-games-and-worlds)).

**The race breaks the friend advice (read in code, not run live):**
- A friend room starts by itself after 90 seconds. Anyone opening the link later lands in a different room.
- "Race again" after a friend race joins the public queue, splitting friends up.

**Do:** hold friend rooms until the host starts, and make "Race again" keep the room. Keep one public queue, for the race only; offer Fake Gus as "play with friends" plus practice.

**Honest to show:** bots labelled as bots (already done); real past runs labelled "Rita's run, Tuesday". Each race's street comes from a seed, so replays look feasible. **Never:** invented player counts, or bots with human names. Hide "0 online". A weekly race time on Instagram is worth trying; I have no evidence for it.

## 3. From first game to second and third
- The NYT Games head said retention tends to improve as subscribers play more of its games ([Digiday, 22 Mar 2023](https://digiday.com/media/the-next-level-for-us-the-new-york-times-eyes-longer-play-sessions-for-games-in-subscription-drive)). No figure given; not proof of cause.
- Roblox's top ranking signals include early exits (one band is under 60 seconds) and days played per user ([docs](https://create.roblox.com/docs/discovery), 2026 footer).

**Do:** after game one, Mr Fitch currently pitches hats. Make the first prompt one door instead: "Today's puzzle", since the goal is daily finishers. Shop after game two. Count three things: played 60 seconds, started a second game, returned next day.

**Goal check:** CrazyGames says strong games see 10-15% back the next day ([docs](https://docs.crazygames.com/resources/basic-launch-metrics/), undated). At that rate, 20 returners needs roughly 130-200 new players, not 100.

## 4. Copy / don't copy
**Copy**
1. No menu for newcomers (Poki).
2. Link straight into a room that stays together (CrazyGames).
3. One daily thing as the next step (my reading of NYT).

**Wrong for Gus now**
1. A Poki-style grid as the front door: Gus's menu already failed with ad visitors.
2. Several public live rooms: they would advertise emptiness.
3. Roblox-style personal recommendations: too little data. Hand-pick the next game.

## Not sourced or checked
- The 20-lookup budget is spent. I have nothing on Coolmath, Gartic Phone, skribbl.io, Jackbox, slither/agar.io, Google Doodles, neal.fun or Mario hubs.
- No numbers found on bots versus empty lobbies, or on second-game rates.
- Pages were read through a summarising tool; recheck figures before publishing.
- I did not play the site or test on a phone.
