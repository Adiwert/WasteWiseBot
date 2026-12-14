# Setup guide

The prototype needs only steps 1-3: it runs on one laptop with simulated phones, a simulated photo check and
no accounts or keys. Steps 4-7 are for later, if the team connects real Gemini and real WhatsApp.

Contents: [1 Install](#1-install) · [2 Settings](#2-settings-env) · [3 Run](#3-run) ·
[Demo Day checklist](#demo-day-checklist) · [Troubleshooting](#troubleshooting) ·
Later: [4 Gemini](#4-later-real-gemini-photo-check) · [5 Twilio sandbox](#5-later-real-whatsapp-twilio-sandbox) ·
[6 Tunnel](#6-later-tunnel-ngrok-or-cloudflare) · [7 JMB/MC alerts](#7-later-jmbmc-alerts-on-real-phones) · [8 Landmarks](#8-landmarks)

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

Not needed for the prototype: with no `.env` everything runs in demo mode. To change a setting:

```bash
copy .env.example .env      # Windows
cp .env.example .env        # macOS / Linux
```

Open `.env` in VS Code (not Notepad, which may save it as `.env.txt`). Every line is explained in the file.
**Never commit `.env`**: it is in `.gitignore`.

## 3 Run

```bash
python run.py
```

Your browser opens http://localhost:8000 by itself and goes to the **live demo** (`python run.py --no-browser`
stops that). Use Chrome or Edge, not a preview inside VS Code. The first start fills an empty database with
10 demo cases (a hotspot at the Playground, a case that came back, a merged duplicate, an assisted report).

- **Start over** on the demo page brings back fresh demo data (or `python -m core.seed --reset` in the terminal).
- `python run.py --lan` lets phones on the same Wi-Fi open the resident chat (`/demo/resident`, also the booth QR code).
- `python run.py --reload` restarts the app when you save a `.py` file (development).
- The database and photos are in `data/`. Delete that folder for a completely fresh start.

How to run the demo itself: see "Running the live demo" in the [README](../README.md#running-the-live-demo-2-minutes).

## 4 Later: real Gemini photo check

1. Go to [Google AI Studio](https://aistudio.google.com/apikey), sign in and create an API key.
2. In `.env`:
   ```
   GEMINI_API_KEY=your-key
   GEMINI_MODEL=gemini-3.8-flash
   ```
3. Restart `python run.py`. The terminal should say `AI tagging: on`.
4. Check one photo on its own: `cd ai_evaluation` then `python tagger.py ..\seed\photos\dumping_slope.jpg`.

Without a key the simulated photo check is used (`core/demo_ai.py`). Set `AI_TAGGING=demo` to keep the
simulated check even with a key (e.g. for a predictable Demo Day), or `AI_TAGGING=off` to have the JMB/MC set
every waste type by hand. Accuracy testing (`ai_evaluation/evaluate.py`) is explained in `ai_evaluation/README.md`.

> The free tier may use your photos to improve Google's products. Use sample photos only, and switch to the
> paid tier before any pilot with residents' real photos.

## 5 Later: real WhatsApp (Twilio sandbox)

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

## 6 Later: tunnel (ngrok or Cloudflare)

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

## 7 Later: JMB/MC alerts on real phones

1. The JMB/MC phone joins the sandbox (step 5.4).
2. In `.env`, list the numbers (comma separated, with country code):
   ```
   JMB_ALERT_NUMBERS=whatsapp:+60123456789,whatsapp:+60198765432
   DASHBOARD_URL=http://localhost:8000
   ```
3. Because of the 24-hour rule, the JMB/MC phone should message the bot at least once a day. Sending
   **`status`** returns a summary (open cases, high risk, hotspots) and keeps alerts flowing.

The on-screen JMB/MC phone on the live demo (`DEMO_JMB_NUMBER`) always gets the alerts too.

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
- [ ] `python -m pytest` passes on the demo laptop, and `python run.py` opens the live demo.
- [ ] Practise the 2-minute demo script in the README twice.
- [ ] Translations checked by native speakers (`bot_whatsapp/messages.py`).
- [ ] Decide whether visitors use their own phones (QR code, needs `--lan` and a hotspot) or only the laptop.

**On the day (Thursday 17 Dec 2026, 4-6pm: set up early)**
1. Laptop on charger, sleep turned off.
2. Activate `.venv`, then `python run.py` (or `python run.py --lan` for the booth QR code).
3. Open `/demo` in full screen (F11) and press **Start over** for fresh demo data.
4. For visitors' phones: turn on your phone's hotspot, connect the laptop and the visitor phones to it, open
   `/booth` on a second screen. The QR code opens the resident chat on their phone.
5. The map background needs internet; everything else works offline.

**If something breaks:** reload the page; press **Start over**; restart `python run.py`. The demo video is the last resort.

---

## Troubleshooting

| Problem | Fix |
| --- | --- |
| `python` is not found | Reinstall Python with "Add Python to PATH" ticked, or use `py` instead of `python` on Windows. |
| `ModuleNotFoundError` | The virtual environment isn't active (`.venv\Scripts\activate`), or run `pip install -r requirements.txt` again. |
| "Address already in use" | Another copy is running: close it, or `python run.py --port 8001`. |
| The page opens inside VS Code, or looks broken | Open http://localhost:8000 in Chrome or Edge while `python run.py` runs. Don't open the .html files directly or with Live Server. |
| The demo page looks unstyled | Hard refresh (Ctrl+F5). The page needs `/static/...` files from the app, so open it through `http://localhost:8000`, not as a file. |
| Map shows pins but no map | The map background needs internet. Pins, popups and the rest still work offline. |
| The resident phone asks for a language again | Normal after **Start over**: every chat starts fresh. |
| Visitors' phones can't open the QR link | Start with `python run.py --lan`, and make sure laptop and phones are on the same Wi-Fi or hotspot. University Wi-Fi often blocks phone-to-laptop traffic: use your phone's hotspot. Windows may ask to allow Python through the firewall: allow it on private networks. |
| Start completely fresh | Stop the app and delete the `data` folder. |

Later, with real services:

| Problem | Fix |
| --- | --- |
| Every case says the photo check failed | Check `GEMINI_API_KEY` and `GEMINI_MODEL`; the case page shows the error. Free-tier limits (429) clear after a wait. |
| Twilio shows error 11200 / no reply | The tunnel isn't running, or the webhook URL doesn't end in `/whatsapp`. |
| Webhook returns 403 "Invalid Twilio signature" | Set `TWILIO_WEBHOOK_URL` in `.env` to the exact URL in the Twilio console and restart. |
| Phone gets no reply at all | That phone's sandbox join expired: send the join code again. |
