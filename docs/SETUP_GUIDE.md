# Setup guide

From a fresh laptop to real WhatsApp reports on the dashboard. Steps 1-3 are enough to develop and
demo with the fake WhatsApp page. Steps 4-6 add Gemini and real WhatsApp.

Contents: [1 Install](#1-install) · [2 Settings](#2-settings-env) · [3 Run](#3-run) · [4 Gemini](#4-gemini-ai-tagging) ·
[5 Twilio sandbox](#5-real-whatsapp-twilio-sandbox) · [6 Tunnel](#6-tunnel-ngrok-or-cloudflare) ·
[7 JMB/MC alerts](#7-jmbmc-alerts) · [8 Landmarks](#8-landmarks) · [Demo Day checklist](#demo-day-checklist) ·
[Troubleshooting](#troubleshooting)

---

## 1 Install

1. Install **Python 3.10 or newer** from [python.org](https://www.python.org/downloads/).
   On Windows tick **"Add Python to PATH"**. The team uses 3.13.
2. Get the code:
   ```bash
   git clone https://github.com/woopaaaa/WasteWiseBot.git
   cd WasteWiseBot
   ```
3. Make a virtual environment (keeps the packages for this project separate) and install:
   ```bash
   python -m venv .venv
   .venv\Scripts\activate          # Windows (cmd or PowerShell)
   source .venv/bin/activate       # macOS / Linux
   pip install -r requirements.txt
   ```
   PowerShell says "running scripts is disabled"? Run this once, then activate again:
   `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`

Every time you open a new terminal: `cd` into the folder and activate `.venv` again.

## 2 Settings (.env)

```bash
copy .env.example .env      # Windows
cp .env.example .env        # macOS / Linux
```

Open `.env` in VS Code (not Notepad, which may save it as `.env.txt`). Every line is optional and explained
in the file. Set at least:

```
PHONE_HASH_SALT=any-long-random-text-you-keep-the-same
```

**Never commit `.env`.** It is in `.gitignore`. If a key is ever pushed by mistake, delete it in the
provider's console and make a new one: deleting the file from GitHub is not enough.

## 3 Run

```bash
python -m core.seed --demo     # optional: 10 demo cases (only added if the database is empty)
python run.py
```

Open http://localhost:8000. The terminal shows whether AI tagging and real WhatsApp are on.

- `python run.py --reload` restarts the app when you save a `.py` file (development).
- `python run.py --lan` lets phones on the same Wi-Fi open the dashboard at `http://<laptop IP>:8000`.
- `python -m core.seed --reset` deletes **all** cases and adds fresh demo data (asks you to type YES first).
- The database and photos are in `data/`. Deleting that folder gives a completely fresh start.

Try it: open the **Fake WhatsApp** page, type `hi`, pick a language, attach a photo (📎), reply with a
landmark number and `yes`. The case appears on the map and the case list. Switch "From" to
**JMB/MC phone (alerts)** to see the alert the JMB/MC would get.

## 4 Gemini (AI tagging)

1. Go to [Google AI Studio](https://aistudio.google.com/apikey), sign in and create an API key.
2. In `.env`:
   ```
   GEMINI_API_KEY=your-key
   GEMINI_MODEL=gemini-3.8-flash
   ```
3. Restart `python run.py`. The terminal should say `AI tagging: on`.
4. Check one photo on its own: `cd ai_evaluation` then `python tagger.py ..\seed\photos\dumping_slope.jpg`.

Without a key everything still works: reports are saved as "Not tagged yet" and the JMB/MC sets the
label on the case page. Accuracy testing (`ai_evaluation/evaluate.py`) is explained in `ai_evaluation/README.md`.

> The free tier may use your photos to improve Google's products. Use sample photos only, and switch to the
> paid tier before any pilot with residents' real photos.

## 5 Real WhatsApp (Twilio sandbox)

1. Make a free account at [twilio.com](https://www.twilio.com/try-twilio).
2. In the Console, copy **Account SID** and **Auth Token** into `.env`:
   ```
   TWILIO_ACCOUNT_SID=ACxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
   TWILIO_AUTH_TOKEN=xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
   ```
3. Open **Messaging > Try it out > Send a WhatsApp message**. Note the sandbox number
   (usually `+1 415 523 8886`) and your **join code** (e.g. `join happy-tiger`). Put them in `.env`:
   ```
   TWILIO_WHATSAPP_FROM=whatsapp:+14155238886
   TWILIO_SANDBOX_JOIN_CODE=join happy-tiger
   ```
4. From your phone, send the join code to the sandbox number on WhatsApp.
5. Start the tunnel (step 6) and paste `https://<your tunnel>/whatsapp` into the sandbox settings under
   **"When a message comes in"**, method **POST**. Save.
6. Restart `python run.py` (it should say `Real WhatsApp: Twilio set up`) and send `hi` to the sandbox number.

Sandbox rules to remember:
- Every phone must send the join code first, and **re-join every 3 days**.
- The bot can only message someone **within 24 hours of their last message** (WhatsApp's rule). Alerts and
  closing messages outside that window are kept and delivered with the next reply instead.
- Twilio sends at most about **1 message per 3 seconds**; the app queues messages to respect that.
- Every message in and out uses trial credit. While testing, set `WASTEWISE_REPLY_MODE=log` to print
  replies in the terminal instead of sending them, and use the fake WhatsApp page for everyday development.

## 6 Tunnel (ngrok or Cloudflare)

Twilio needs a public HTTPS address that reaches your laptop. Pick one:

**ngrok**
1. Sign up at [ngrok.com](https://ngrok.com), install it, and run once: `ngrok config add-authtoken <your token>`
2. `ngrok http 8000`
3. Copy the `https://....ngrok-free.app` address. The webhook is that address + `/whatsapp`.
4. The free address can change each time you start ngrok. If you claim the free static domain in the ngrok
   dashboard (Domains), you can start ngrok with it and never update Twilio again; the dashboard shows the command.

**Cloudflare (no account needed)**
`cloudflared tunnel --url http://localhost:8000` and use the `https://....trycloudflare.com` address it prints.

Through the tunnel only `/whatsapp` and `/health` answer. The dashboard, fake WhatsApp page and API return
"Not found" to the internet on purpose (there is no login). You still use them at `http://localhost:8000`.

## 7 JMB/MC alerts

1. The JMB/MC phone joins the sandbox (step 5.4).
2. In `.env`, list the numbers (comma separated, with country code):
   ```
   JMB_ALERT_NUMBERS=whatsapp:+60123456789,whatsapp:+60198765432
   DASHBOARD_URL=http://localhost:8000
   ```
3. Because of the 24-hour rule, the JMB/MC phone should message the bot at least once a day. Sending
   **`status`** returns a summary (open cases, high risk, hotspots) and keeps alerts flowing.

The pretend JMB/MC phone on the fake WhatsApp page (`DEMO_JMB_NUMBER`) always gets the alerts too, for demos.

## 8 Landmarks

The places residents choose from are in **`seed/landmarks.csv`** (number, name, GPS, who cleans it, next to a
drain). The six now are placeholders: replace them with the 8-10 places confirmed with the JMB/MC, then restart
the app. Columns:

| Column | Example | Notes |
| --- | --- | --- |
| number | 3 | what residents reply with; keep numbers stable once residents use them |
| name | Playground | shown in WhatsApp and on the dashboard |
| lat, lng | 3.0796, 101.6165 | right-click the spot in Google Maps to copy them |
| owner | JMB/MC or MBPJ | who cleans it: strata (JMB/MC) or council (MBPJ) |
| near_drain | 1 or 0 | adds +15 to the health risk score |

Removing a row hides that landmark (old cases keep it).

---

## Demo Day checklist

**The week before**
- [ ] Top up Twilio credit (see `docs/BUDGET_AND_MATERIALS.md`) and check the Gemini key works.
- [ ] Final landmark list in `seed/landmarks.csv`; translations checked by native speakers.
- [ ] `python -m pytest` passes on the demo laptop.
- [ ] Print the booth QR (open `/booth`, or `/booth/qr.svg` to print just the code).

**On the day (Thursday 17 Dec 2026, 4-6pm: set up early)**
1. Laptop on charger, sleep turned off, phone hotspot ready as backup internet.
2. `.venv` activated, `python -m core.seed --reset` (fresh demo data), then `python run.py`.
3. Start the tunnel, paste the new `/whatsapp` address into Twilio if it changed.
4. Team phones and the JMB/MC demo phone re-join the sandbox (it expires every 3 days).
5. Send one test report from a phone; check it appears on the map and the alert arrives.
6. Open `/booth` full screen (F11) on the booth screen.

**Live demo script (about 2 minutes)**
1. Phone: send a photo → pick a place → YES. The bot replies with the report number.
2. Map: the new pin turns orange; open the popup.
3. Case list: highest health risk first; open the case and show the risk reasons and AI tag.
4. Show the hotspot (Playground in the demo data) and a "Came back" case.
5. Correct a label, assign it, then close it with an after-photo: the phone receives the closing message.
6. Monthly report → Save as PDF.

**If something breaks:** use the fake WhatsApp page on the laptop (same bot, same database), and the
demo video as the last resort.

---

## Troubleshooting

| Problem | Fix |
| --- | --- |
| `ModuleNotFoundError` | The virtual environment isn't active, or run `pip install -r requirements.txt` again. |
| `AI tagging: off` | `GEMINI_API_KEY` missing in `.env`, or the file is called `.env.txt` (Windows hides the extension). |
| Every case says "Tagging failed" | Check the key and the model name; the case page shows Gemini's error. Free-tier limits (429) clear after a wait. |
| Twilio shows error 11200 / no reply | The tunnel isn't running, the webhook URL is wrong, or it doesn't end in `/whatsapp`. |
| Webhook returns 403 "Invalid Twilio signature" | Set `TWILIO_WEBHOOK_URL` in `.env` to the exact URL in the Twilio console and restart. |
| Webhook returns 503 | Twilio keys are missing in `.env`. |
| Bot says nothing on WhatsApp but the terminal prints the reply | `WASTEWISE_REPLY_MODE=log` is set; change it to `twiml`. |
| Phone gets no reply at all | That phone's sandbox join expired: send the join code again. |
| JMB/MC alerts don't arrive | The JMB/MC phone hasn't messaged the bot in 24 hours (send `status`), or its number isn't in `JMB_ALERT_NUMBERS`. |
| Map pins but no map | The map tiles need internet. Pins, popups and the rest still work offline. |
| "Address already in use" | Another copy is running: close it, or `python run.py --port 8001`. |
| Start completely fresh | Stop the app and delete the `data` folder. |
