# Islamic Sage: Instagram post queue

Approved reels wait in `posts/YYYY-MM-DD/HHMM/` (India time): `1.mp4` (9:16, under 20 MB), `caption.txt`, and an optional `thumb.txt` (the cover frame in ms).
`.github/workflows/post.yml` checks every 15 minutes and posts what is due (one per run; more than 3 hours late is skipped).
`refresh-token.yml` keeps the Instagram token alive every Monday.

Reels are made and checked in the private studio repo and queued here only after the owner approves them.

Secrets: `IG_TOKEN` (Instagram token from the Meta app dashboard), `IG_USER_ID` (Instagram account ID),
`GH_PAT` (a GitHub token allowed to update this repo's secrets).
