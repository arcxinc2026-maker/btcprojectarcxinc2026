# How a scheduled run posts to @whatsgusupto

1. Work out today's date in America/New_York. Find the entry for today in `schedule.json` under the kind you were asked to post (`reels`, `reels_pm`, `feed` or `cards`). No entry: stop and report "nothing scheduled".
2. In Claude in Chrome (the user's Chrome, already signed in as whatsgusupto), check it isn't already posted: for a feed picture look at https://www.instagram.com/whatsgusupto/ , for a Reel look at https://www.instagram.com/whatsgusupto/reels/ (Reels are kept off the main grid) and open the newest one or two to compare captions. If this caption's first line is already there, stop: it was already posted.
3. Click the "Post" link under "Create new" (sidebar), find the hidden file input inside the "Create new post" dialog and upload the file with the file_upload tool (files must be under 3.8 MB; they are).
4. Crop step: open the crop-size button (bottom-left of the preview) and choose "Original" so nothing is cut off. Click Next, Next.
5. Click the "Add a caption..." box, type the caption (use shift+Return for the blank line), click "Share", wait until "Your post/reel has been shared." appears.
6. REELS ONLY: keep Reels off the profile grid (the grid is for Gus scenes only). Open https://www.instagram.com/whatsgusupto/reels/, open the newest Reel, click "More options" (the ... button). If the menu shows "Remove from profile grid", click it and wait for the "Removed from profile grid" toast. If it shows "Add to profile grid", it is already off the grid: click Cancel. Never remove feed pictures from the grid.
7. Report what was posted, with the caption's first line (and, for a Reel, that it is off the grid).
Do not post anything not in schedule.json, do not follow/unfollow, comment or message anyone, and do not delete anything.

## Character cards (the "cards" list)
Square pictures of Gus or one object on a coloured background, drawn from the game. They are feed pictures and stay ON the grid. Post them exactly like a feed picture (steps 1-5 and 7, never step 6), using the "cards" list. The square crop Instagram offers is already right.

## Evening Reels (the "reels_pm" list)
A second Reel each day. Post it exactly like a morning Reel (steps 1-7, including step 6: keep it off the profile grid), using the "reels_pm" list.
