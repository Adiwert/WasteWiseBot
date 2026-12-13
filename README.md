# Mentari CleanWatch (WasteWise Desa Mentari)

A WhatsApp-based rubbish reporting and monitoring prototype for Desa Mentari, Petaling Jaya.
Residents send a photo to a WhatsApp bot and pick a nearby landmark by number. No app, no login.
Google Gemini tags the photo, the system scores its health risk, merges duplicate reports,
spots hotspots and rubbish that comes back after a cleanup, and alerts the JMB/MC on WhatsApp.
The JMB/MC works through the cases on a local dashboard, closes them with an after-photo,
and the resident gets a closing message.

MPU3422 Community Service for Planetary Health, Sunway University. Tutorial 11, Group 1.
Theme 4: Clean Environment Monitoring. SDG 11.6, 3.3 / 3.9, 12.

```
Resident (WhatsApp)                         JMB/MC
   | photo + landmark number + YES             ^  WhatsApp alerts (new case, hotspot)
   v                                           |
Twilio sandbox --(ngrok tunnel)--> /whatsapp --+--> bot conversation (4 languages)
Fake WhatsApp page (no Twilio) --> /chat ------+         |
Assisted report form (no smartphone) ----------+         v
                                                  SQLite database  <-- Gemini tag (background)
                                                         |               duplicate rule
                                                         |               returned rule (14 days)
                                                         |               health risk score
                                                         v               hotspot rule (3 in 7 days)
                         Live map  ·  Case list (by risk)  ·  Case page (assign / escalate /
                         correct label / close)  ·  Monthly council report  ·  Booth screen
```

## Quick start (about 5 minutes)

You need Python 3.10 or newer ([python.org](https://www.python.org/downloads/), tick "Add Python to PATH").

```bash
# 1. In the project folder, make a virtual environment and install everything
python -m venv .venv
.venv\Scripts\activate            # Windows
# source .venv/bin/activate       # macOS / Linux
pip install -r requirements.txt

# 2. Settings: copy the example and fill in what you have (everything is optional)
copy .env.example .env            # Windows
# cp .env.example .env             # macOS / Linux

# 3. (optional) demo data: 10 cases with a hotspot, a returned case and a duplicate
python -m core.seed --demo

# 4. Start the app
python run.py
```

Open **http://localhost:8000**. The home page links to every page:

| Page | URL | What it is |
| --- | --- | --- |
| Fake WhatsApp | `/dev/fake-whatsapp` | Report like a resident without Twilio. Also the Demo Day backup. Pick "JMB/MC phone" to see alerts. |
| Live map | `/dashboard/map` | Landmark pins: red = hotspot, orange = open cases, green = clear |
| Cases | `/dashboard-b/cases` | Sorted by health risk, with filters. Click a case to assign, escalate, correct the label or close it. |
| Assisted report | `/dashboard/assisted-report` | JMB/MC or a block rep reports for a resident without a smartphone |
| Monthly report | `/dashboard-b/reports/monthly` | For MBPJ and the JMB/MC. "Save as PDF" prints it. |
| Booth screen | `/booth` | QR code to join the WhatsApp bot + live map, for Demo Day |
| Stats (JSON) | `/api/stats` | Success indicators: reports per week, time to clear, recurrence rate... |

With no `.env` the app runs fully on the fake WhatsApp page. Add a Gemini key for AI tagging and
Twilio keys for real WhatsApp: see **[docs/SETUP_GUIDE.md](docs/SETUP_GUIDE.md)**.

## Run the tests

```bash
python -m pytest
```

64 tests cover the bot conversation in all four languages, the duplicate, hotspot and returned rules,
the risk score, the JMB/MC actions, closing messages, the assisted form, every page, the Twilio
signature check and privacy (no phone numbers stored). No API keys needed: Gemini and Twilio are faked.
Darv's `ai_evaluation/test_rules.py` runs as part of it. Results: [docs/TESTING_REPORT.md](docs/TESTING_REPORT.md).

## How it works

1. **Report.** A resident messages the bot (or a JMB/MC member uses the assisted form). First time only,
   the bot asks for a language: Bahasa Malaysia, English, 中文 or தமிழ். Then: photo, landmark number, YES.
   The bot only takes rubbish reports; anything else gets *"I can only take rubbish reports. Send a photo to start."*
2. **Tag.** As soon as the photo arrives, Gemini tags it in the background (`ai_evaluation/tagger.py`):
   illegal dumping, bulky waste, overflowing bin, littering, drain blockage or not rubbish, plus size
   and visible standing water. If Gemini is sure the photo shows no rubbish, the bot asks for a proper photo.
   If it is unsure, the report is kept and flagged for the JMB/MC to check.
3. **Rules** (`core/cases.py` runs them in this order):
   - **Duplicate** (`core/rules.py`): the same photo within 7 days, or the same landmark + same waste type
     while the first case is still open, within 48 hours, is merged into the first case.
   - **Returned** (`ai_evaluation/recurrence.py`): a new report within 14 days of a cleanup at the same
     landmark gets the status *Returned*.
   - **Health risk score** (`ai_evaluation/risk.py`): 0-100 from waste type, size, standing water,
     next to a drain, recent reports and returned, with the reasons shown on the case page.
   - **Hotspot** (`core/rules.py`): 3 or more cases at one landmark in 7 days (duplicates and
     not-rubbish don't count). The JMB/MC gets one hotspot alert when it happens.
4. **Alert.** The JMB/MC gets a WhatsApp alert for each new case (place, type, risk, link).
5. **Act.** On the case page the JMB/MC can correct the label (the risk is scored again), assign it,
   escalate it to MBPJ, or close it with an after-photo. Closing also closes the merged duplicates and sends
   every reporter a closing message in their language.
6. **Report.** The monthly report gives MBPJ and the JMB/MC the numbers: cases by place, type, status and
   risk, time to clear, recurrence rate, reports per week and the escalated cases.

Case statuses: **New, Assigned, Escalated, Returned, Resolved**.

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
run.py                  python run.py starts it
core/                   tech lead (Stewart)
  config.py               every setting, read from .env
  schema.sql, db.py       SQLite database (docs/DATABASE.md)
  rules.py                duplicate rule and hotspot rule
  cases.py                create / tag / process / act on cases (the pipeline)
  notify.py               WhatsApp alerts and closing messages (Twilio or demo inbox)
  privacy.py              phone number hashing
  access.py               keeps the dashboard off the tunnel
  api.py                  JSON endpoints (/api/...)
  seed.py                 loads seed/landmarks.csv, demo data
bot_whatsapp/           Naik (bot, Twilio) and Goyu (languages)
  main.py                 the conversation (/chat)
  whatsapp.py             Twilio webhook (/whatsapp)
  messages.py             every bot message in BM, English, Chinese and Tamil
ai_evaluation/          Darv
  tagger.py               Gemini tagging
  risk.py                 health risk score
  recurrence.py           returned-within-14-days rule
  evaluate.py, labels.csv tagging accuracy test (report.md)
dashboard_a/            Goyu: fake WhatsApp page, live map, assisted form, booth screen
dashboard_b/            Michael: case list and detail, closing flow, monthly report
seed/                   landmarks.csv (Kai Hong to confirm) and the team's sample photos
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

- Everyone works on their own branch (`bot-whatsapp`, `dashboard-a`, `dashboard-b`, ...). Only the tech lead merges into `main`.
- Before pushing: `python -m pytest` must pass.
- Flag any change to `core/schema.sql` or to another person's module to the tech lead first.
- Friday integration: the tech lead merges, then runs the tests and the demo script in [docs/SETUP_GUIDE.md](docs/SETUP_GUIDE.md#demo-day-checklist).

More detail: [docs/INTEGRATION_NOTES.md](docs/INTEGRATION_NOTES.md) (what was merged and what each person still needs to do),
[docs/BUDGET_AND_MATERIALS.md](docs/BUDGET_AND_MATERIALS.md) (materials, resources and costs).
