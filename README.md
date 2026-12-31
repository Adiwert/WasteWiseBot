# WasteWiseBot

A rubbish reporting and monitoring **prototype** for Desa Mentari, Petaling Jaya.
Residents report rubbish on WhatsApp: a photo, the nearest landmark's number, YES. No app, no login.
The system checks the photo, merges duplicate reports, scores the health risk, spots hotspots and
rubbish that comes back after a cleanup, and alerts the JMB/MC. The JMB/MC acts on the case, closes it
with an after-photo, and the resident gets a closing message.

**Try it now:** WasteWiseBot is deployed, and anyone can open it in a browser at
**https://wastewisebot.onrender.com/demo**. There is nothing to install. It runs on Render's free plan, so if
nobody has used it for 15 minutes, the first visit takes about a minute to wake up.

One name for everything: the app, the GitHub repo and the website are all **WasteWiseBot**.
(The bot introduces itself to residents as "WasteWise Desa Mentari"; the half-done poster still says
"Mentari CleanWatch" and should be changed to match.)

MPU3422 Community Service for Planetary Health, Sunway University. Tutorial 11, Group 1.
Theme 4: Clean Environment Monitoring. SDG 11.6, 3.3 / 3.9, 12.

**This is a dummy prototype.** The phones are on screen, the photo check is simulated, and no message
leaves the laptop, so it runs with no API keys, no Twilio account and no internet (except the map
background). The bot, database, rules and messages are real code. Gemini and Twilio can be switched on
later with keys in `.env` (see [docs/SETUP_GUIDE.md](docs/SETUP_GUIDE.md)).

```
 Resident's phone              Case journey (live)                 JMB/MC manager's phone
 (on screen)                                                       (on screen)
 photo, place, YES  ──>  Report received                          lock screen
                         Photo checked (simulated)                   │
                         Duplicate check                             │
                         Health risk                                 │
                         Hotspot check                               │
                         JMB/MC alerted  ─────────────────────>  WhatsApp alert + buttons
                         JMB/MC action   <─────────────────────  Assign / Escalate / Mark as cleared
 lock-screen message <── Cleared and resident told
```

## Quick start

You need Python 3.10 or newer ([python.org](https://www.python.org/downloads/), tick "Add Python to PATH").

```bash
# in the WasteWiseBot folder
python -m venv .venv
.venv\Scripts\activate            # Windows      (macOS / Linux: source .venv/bin/activate)
pip install -r requirements.txt
python run.py
```

Your browser opens **http://localhost:8000** by itself (if not, type that address into Chrome or Edge).
Keep the terminal open while you use it; `Ctrl+C` stops the app. The first start fills the database with 10 demo cases.

> **Use a real browser, not a preview inside VS Code.** The pages come from the running app, so opening
> `web/demo.html` with VS Code's Live Server / Live Preview shows a broken page. Run `python run.py` in VS Code's
> terminal, then use Chrome or Edge.

**Online version:** the same app is live at **https://wastewisebot.onrender.com/demo**, published from this repo on
Render. Every push to `main` updates the website by itself. How it was set up: [docs/PUBLISH_ONLINE.md](docs/PUBLISH_ONLINE.md).

Every page below opens online too: add its URL to `https://wastewisebot.onrender.com`
(for example https://wastewisebot.onrender.com/dashboard/map), or to `http://localhost:8000` when you run it yourself.

| Page | URL | What it shows |
| --- | --- | --- |
| **Live demo** | `/demo` | The resident's phone, the case's journey and the JMB/MC manager's phone side by side |
| Map | `/dashboard/map` | A numbered pin per place. Hazard-tape ring = hotspot, orange = open cases, green = clear |
| Cases | `/dashboard-b/cases` | Every case, highest health risk first, with filters |
| Case page | `/dashboard-b/cases/WW-0005` | Photos, the journey, health risk and the JMB/MC actions |
| Assisted report | `/dashboard/assisted-report` | A JMB/MC member reports for a resident without a smartphone |
| Monthly report | `/dashboard-b/reports/monthly` | For MBPJ and the JMB/MC. "Save as PDF" prints it |
| Booth | `/booth` | Demo Day screen: QR code + live map |
| Resident phone only | `/demo/resident` | The chat on its own, for a visitor's phone (start with `python run.py --lan`) |

### Running the live demo (2 minutes)

1. **Resident's phone:** type `hi`, tap a language, tap the clip and pick a sample photo, tap the place, tap **Yes**.
   The bot answers with the case number, and the phone locks itself a few seconds later.
2. **Middle:** the case's journey lights up station by station: photo checked, duplicate check, health risk,
   hotspot check, JMB/MC alerted.
3. **JMB/MC phone:** the alert arrives on the lock screen. Tap it to open the chat, then tap **Mark as cleared**
   (or Assign / Escalate first).
4. **Resident's phone:** the closing message appears on the lock screen. The journey reaches its last station.
5. Report the same sample photo at the same place again. If the first case is still open, the new report is
   added to it (duplicate). If it was already cleared, the new case is flagged "came back".
6. **Start over** (top right) brings back the fresh demo data.

## Run the tests

```bash
python -m pytest
```

75 tests cover the live demo, the public website mode and the simulated photo check, the bot conversation in all four languages,
the duplicate, hotspot and returned rules, the risk score, the JMB/MC actions, closing messages, the assisted
form, every page, the Twilio signature check and privacy (no phone numbers stored). No API keys needed.
Darv's `ai_evaluation/test_rules.py` runs as part of it. Results: [docs/TESTING_REPORT.md](docs/TESTING_REPORT.md).

## How it works

1. **Report.** A resident messages the bot (or a JMB/MC member uses the assisted form). First time only,
   the bot asks for a language: Bahasa Malaysia, English, 中文 or தமிழ். Then: photo, landmark number, YES.
   The bot only takes rubbish reports; anything else gets *"I can only take rubbish reports. Send a photo to start."*
2. **Photo check.** As soon as the photo arrives it is checked in the background and gets one of six types
   (illegal dumping, bulky waste, overflowing bin, littering, drain blockage, not rubbish), a size and
   whether water is standing. In the prototype this is **simulated** (`core/demo_ai.py`): the four sample
   photos always get the same answer. With a `GEMINI_API_KEY`, Darv's real Gemini tagger
   (`ai_evaluation/tagger.py`) is used instead, with the same answer format.
3. **Rules** (`core/cases.py` runs them in this order):
   - **Duplicate** (`core/rules.py`): the same photo within 7 days, or the same landmark and waste type while
     the first case is still open and within 48 hours, is added to the first case.
   - **Returned** (`ai_evaluation/recurrence.py`): a new report within 14 days of a cleanup at the same
     landmark gets the status *Returned*.
   - **Health risk** (`ai_evaluation/risk.py`): 0-100 from waste type, size, standing water, next to a drain,
     recent reports and returned, with the reasons shown.
   - **Hotspot** (`core/rules.py`): 3 or more cases at one landmark in 7 days. One hotspot alert when it happens.
4. **Alert.** The JMB/MC gets a WhatsApp alert with the place, type, risk and a link (on screen in the prototype).
5. **Act.** The JMB/MC assigns, escalates to MBPJ, corrects the waste type, or clears the case with an
   after-photo, from the phone buttons or the case page. Clearing also clears the merged reports and sends
   every reporter a closing message in their language.
6. **Report.** The monthly report gives MBPJ and the JMB/MC the numbers: time to clear, recurrence, reports per
   week, places, types, statuses, risk and the escalated cases.

Case statuses: **New, Assigned, Escalated, Returned, Resolved**.

## The look

The interface borrows from the estate itself rather than a generic dashboard kit: the green estate signboard
(white keyline), concrete grey, complaint slips with a tear-off stub for cases, hazard tape for hotspots, and
an LRT-style strip map for each case's journey. Type is Barlow / Barlow Semi Condensed (highway-sign lettering),
stored in `web/static/fonts` so it works offline. Shared styles: `web/static/theme.css` and `dashboard.css`.

## Privacy and safety

- Phone numbers are never stored: only a salted hash (`core/privacy.py`). The number is kept in memory for
  24 hours so the closing message can be sent, which is also WhatsApp's own 24-hour limit.
- When the app is reachable through ngrok, only `/whatsapp` and `/health` are public. The dashboard (photos,
  cases) only opens on the laptop or the same Wi-Fi (`core/access.py`). There are no logins (out of scope).
- API keys live only in `.env`, which is in `.gitignore`. Never commit it.
- Use sample photos only. Gemini's free tier may use inputs to improve Google's products: switch to the
  paid tier before any real pilot with residents' photos.
- No block leaderboard, no names, no faces or car plates in the poster or slides.

## Project structure

```
app.py                  the one app: includes every router below           (tech lead)
run.py                  python run.py starts it (--lan for phones on the same Wi-Fi)
core/                   tech lead (Stewart)
  config.py               every setting, read from .env
  schema.sql, db.py       SQLite database (docs/DATABASE.md)
  rules.py                duplicate rule and hotspot rule
  cases.py                create / check / process / act on cases (the pipeline)
  demo_ai.py              simulated photo check for the prototype
  demo.py                 live demo screen endpoints (/demo)
  journey.py              a case's journey, step by step (demo screen and case page)
  notify.py               alerts and closing messages (on-screen inbox, or Twilio)
  privacy.py              phone number hashing
  access.py               keeps the dashboard off the internet
  api.py                  JSON endpoints (/api/...)
  seed.py                 loads seed/landmarks.csv, demo data
web/                    tech lead: the live demo page, shared look (theme.css, dashboard.css, fonts)
bot_whatsapp/           Naik (bot, Twilio) and Goyu (languages)
  main.py                 the conversation (/chat)
  whatsapp.py             Twilio webhook (/whatsapp), for later
  messages.py             every bot message in BM, English, Chinese and Tamil
ai_evaluation/          Darv: Gemini tagger, health risk score, recurrence rule, accuracy test
dashboard_a/            Goyu: live map, assisted form, booth screen, the older fake WhatsApp test page
dashboard_b/            Michael: case list, case page, closing flow, monthly report
seed/                   landmarks.csv (placeholders) and the team's four sample photos
tests/                  pytest suite (python -m pytest)
docs/                   setup guide, database, budget, testing report, integration notes
data/                   created when the app runs: database and photos (not in git)
```

## Team

| Role | Person | Owns |
| --- | --- | --- |
| Tech lead | Stewart | repo, `core/`, schema, duplicate and hotspot rules, integration, testing |
| Bot and WhatsApp | Naik | `bot_whatsapp/` conversation and Twilio webhook, alerts |
| AI and evaluation | Darv | `ai_evaluation/`: Gemini tagging, risk score, recurrence, accuracy test |
| Dashboard A | Goyu | `dashboard_a/`: fake WhatsApp, map, assisted form, languages |
| Dashboard B | Michael | `dashboard_b/`: case detail, closing flow, monthly report |
| Research and co-design | Kai Hong | `seed/landmarks.csv`, seed data, consent text, demo video |
| Literature and problem | Artyom | risk weight sources, bot message translations |
| Report and pitch | Krishanth | poster, booth, slides |

## Working together

- `main` has everything. Pull it before starting: `git checkout main` then `git pull`.
- Small fixes can go straight to `main`; bigger changes on your own branch, merged by the tech lead.
- Before pushing: `python -m pytest` must pass.
- Flag any change to `core/schema.sql` or to another person's module to the tech lead first.
- Friday integration: the tech lead merges, then runs the tests and the demo script in [docs/SETUP_GUIDE.md](docs/SETUP_GUIDE.md#demo-day-checklist).

More detail: [docs/INTEGRATION_NOTES.md](docs/INTEGRATION_NOTES.md) (what was merged and what each person still needs to do),
[docs/BUDGET_AND_MATERIALS.md](docs/BUDGET_AND_MATERIALS.md) (materials, resources and costs).
