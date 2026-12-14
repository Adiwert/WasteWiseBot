# Publish the prototype online (Render, free)

Result: a public link such as `https://wastewisebot.onrender.com` that anyone can open on a laptop
or phone, with the live demo, map, cases and monthly report.

## Why Render and not Vercel

Vercel runs Python as short-lived functions: no saved files, no SQLite, and work that continues after a reply
(the photo check, the alerts) can be cut off. This app needs one normal Python process with a database file,
which is what Render's free web service gives. Everything Render needs is already in the repo:
`render.yaml` (settings) and `.python-version` (Python 3.13).

## Steps (about 10 minutes, once)

1. **Push `main` to GitHub** (in the WasteWiseBot folder):
   ```bash
   git push origin main
   ```
2. Go to **https://render.com** and sign in with **GitHub**.
3. Click **New +** > **Blueprint**.
4. Connect the **WasteWiseBot** repository. Render asks GitHub for permission to read it.
   The repo belongs to the `woopaaaa` account: if that isn't you, the owner has to approve Render's access
   (or do steps 2-6 themselves).
5. Render reads `render.yaml` and shows one free web service, **wastewisebot**. Click **Apply** (or
   **Deploy Blueprint**).
6. Wait for the build (3-5 minutes) until it says **Live**. The address is at the top of the service page:
   `https://wastewisebot.onrender.com` (if someone else already took that name, Render adds a few letters,
   e.g. `wastewisebot-ab12.onrender.com`; the app works the same either way).

From then on, **every push to `main` updates the website by itself**.

## What to expect

- **Sleeps when nobody uses it.** After 15 minutes with no visitors the free service sleeps; the next visit takes
  about a minute to wake it. Open the link a few minutes before you present.
- **Starts fresh after a restart.** The free service doesn't keep files, so the 10 demo cases come back each
  time it wakes, restarts or redeploys. That suits a dummy prototype.
- **Sample photos only.** Because anyone can open it, visitors can't upload their own photos (the setting
  `PUBLIC_DEMO=true` in `render.yaml`). Closing a case uses the stand-in after-photo.
- **Shared by everyone.** All visitors see the same cases and the same JMB/MC phone, and **Start over** resets
  it for everyone. Each visitor's own chat on the resident phone stays separate.
- **Booth QR code works on mobile data.** On the public site, `/booth` shows a QR code that opens the resident
  chat on any phone. No shared Wi-Fi needed.

## If something goes wrong

| Problem | Fix |
| --- | --- |
| The repo isn't in Render's list | In Render's GitHub connection, give access to WasteWiseBot (the repo owner may need to approve). |
| Build failed | Open the deploy log on Render. A failure in `pip install` usually clears with **Manual Deploy > Clear build cache & deploy**. |
| "Service unavailable" for a minute | It was asleep. Wait a minute and refresh. |
| The site shows old code | Check you pushed: `git status` should say "up to date with 'origin/main'". |
