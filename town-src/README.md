# Gus's town (/town)
`public/town.html` and `public/town-*.html` are built files. Don't edit them by hand.
- `city.js` the town, `wear.js` hats and extras, `bridge.js` runs inside each game when it is opened from the town.
- `LIVE=1 python3 build.py` rebuilds them from the live game pages plus these files (paths at the top of build.py point at the build machine).
- After changing a game page in `public/`, rebuild so the town's copy matches.
- The end-card button is the `townOffer` script at the bottom of each live page.
