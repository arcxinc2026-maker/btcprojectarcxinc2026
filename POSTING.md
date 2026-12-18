# How a scheduled run posts to @whatsgusupto

1. Work out today's date in America/New_York. Find the entry for today in `schedule.json` under the kind you were asked to post (`reels` or `feed`). No entry: stop and report "nothing scheduled".
2. In Claude in Chrome (the user's Chrome, already signed in as whatsgusupto), open https://www.instagram.com/whatsgusupto/ and check that a post with this caption's first line is not already there. If it is, stop: it was already posted.
3. Click the "Post" link under "Create new" (sidebar), find the hidden file input inside the "Create new post" dialog and upload the file with the file_upload tool (files must be under 3.8 MB; they are).
4. Crop step: open the crop-size button (bottom-left of the preview) and choose "Original" so nothing is cut off. Click Next, Next.
5. Click the "Add a caption..." box, type the caption (use shift+Return for the blank line), click "Share", wait until "Your post/reel has been shared." appears.
6. Report what was posted, with the caption's first line.
Do not post anything not in schedule.json, do not follow/unfollow, comment or message anyone.
