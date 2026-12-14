# Integration notes (tech lead)

## 13 Dec 2026: dummy prototype and new interface

The team agreed the Demo Day version is a **dummy prototype**: it shows the whole idea on screen without real
WhatsApp, real AI or real landmarks. Everything is now on `main` (no separate integration branch).

| What | Where |
| --- | --- |
| Simulated photo check, used when there is no Gemini key (same answer format as Darv's tagger) | `core/demo_ai.py` |
| Live demo screen: resident phone, case journey, JMB/MC phone with lock-screen alerts and buttons | `web/demo.html`, `web/static/demo/`, `core/demo.py` |
| A case's journey, step by step (shared by the demo screen and the case page) | `core/journey.py` |
| New look for every page: estate signboard header, concrete grey, complaint-slip tickets, hazard tape, strip map | `web/static/theme.css`, `dashboard.css`, fonts |
| Map redrawn: numbered pins, hazard-tape ring for hotspots, places list | `dashboard_a/static/map.*` (Goyu's logic kept) |
| Case list, case page and monthly report redrawn on the new look | `dashboard_b/routes.py` (Michael's routes and actions kept) |
| Booth QR code opens the resident chat on a visitor's own phone (same Wi-Fi) | `dashboard_a/static/booth.html` |
| An empty database gets the 10 demo cases on first start; `/` opens the live demo | `app.py` |
| Public website on Render (free): `render.yaml`, public demo mode with sample photos only | `docs/PUBLISH_ONLINE.md` |

The real Twilio webhook and Gemini tagger are still in the code and still tested, ready if the team ever
connects them. The older fake WhatsApp test page (`/dev/fake-whatsapp`) still works but is no longer in the menu.

---

## 10 Dec 2026: first integration

What was on each branch, how it was merged, what changed in each person's files and why,
and what each person still needs to do before Demo Day (Thursday 17 Dec 2026).

## 1 Branches reviewed

| Branch | Owner | What was there |
| --- | --- | --- |
| `main` | Darv | `ai_evaluation/`: Gemini tagger, health risk score, recurrence rule, accuracy script (26 labelled photos, 92% exact), rule tests |
| `bot-whatsapp` | Naik | `bot_whatsapp/main.py` conversation saving reports as JSON files; `whatsapp.py` Twilio adapter run as a second server |
| `dashboard-b` | Michael | case list, case detail with before/after photos, closing flow with label correction, monthly report, all reading the bot's JSON files |
| `dashboard-a` | Goyu | already contained `dashboard-b`; fake WhatsApp page, live map, assisted report form, BM / English / Chinese messages, Gemini plugged into the bot |

All three branches were merged into a new `integration` branch (from `main`) **with no conflicts**, keeping
everyone's commit history. The tech lead's work goes on top as one commit.

## 2 What changed, file by file

**New (tech lead)**: `app.py`, `run.py`, `core/` (config, schema, db, rules, cases, notify, privacy, access, api, seed),
`tests/`, `docs/`, `seed/landmarks.csv`, `requirements.txt`, `.env.example`, `.gitignore`, `pytest.ini`.

| File | Owner | Change | Why |
| --- | --- | --- | --- |
| `bot_whatsapp/main.py` | Naik / Goyu | Now an `APIRouter`; `handle_message()` is shared by `/chat` and `/whatsapp`; reports saved through `core.cases`; landmarks read from the database; language remembered in the database by hash; not-rubbish check; a new photo restarts a report; pending closing messages added to replies; JMB/MC `status` reply | one app, one database, plan requirements |
| `bot_whatsapp/whatsapp.py` | Naik | Router in the main app (no second server); settings from `core.config`; webhook URL rebuilt from tunnel headers when not set; always answers with TwiML (empty in `log` mode) | the old `from main import chat` only worked from inside the folder; ngrok URLs change |
| `bot_whatsapp/messages.py` | Goyu | Tamil added to every message; new `not_rubbish` and `closing` messages; Tamil yes/no/cancel words | plan: 4 languages |
| `dashboard_a/data.py` | Goyu | Reads the database; hotspots from the real rule | as the file's own comment planned |
| `dashboard_a/routes.py` | Goyu | Assisted reports go through `core.cases` (tagging, duplicates, risk, alerts); temp echo webhook replaced by a fake Twilio webhook that talks to the real bot; fake inbox for alerts and closing messages; map data has hotspot count and near-drain; booth page and QR code | integration |
| `dashboard_a/static/fake_whatsapp.*` | Goyu | More fake numbers + "JMB/MC phone"; shows messages the system sends on its own | demo alerts without Twilio |
| `dashboard_a/static/map.*` | Goyu | Hotspot count and near-drain in the popup; pins no longer hide under the legend | |
| `dashboard_a/static/assisted_report.*` | Goyu | Text from the server escaped; hint when there is no photo | safety |
| `dashboard_b/routes.py` | Michael | Reads and writes the database; list sorted by health risk with filters (place, type, label check); hotspot banner; risk badge and reasons; AI tag; photo history includes duplicates; timeline from real events; **assign, escalate to MBPJ and correct label**; monthly report adds time to clear, recurrence, reports per week, council areas, escalated cases | plan: JMB/MC actions, list by risk |
| `seed/photos/` | Michael | moved from `dashboard_b/photos/`; used for demo data | |
| `ai_evaluation/` | Darv | **unchanged** (only an empty `__init__.py`) | |

**Removed** (replaced by the main app or the database): `dashboard_a/dev_server.py`, `dashboard_b/dev_server.py`,
`dashboard_b/main.py` (old sample-data version), `dashboard_a/sample_data.py`, `dashboard_a/requirements.txt`,
`dashboard_a/.gitignore`, and committed `__pycache__` files. Everything is still in the git history.

## 3 Decisions to know about

- **Duplicate rule**: same photo in 7 days, or same landmark + same waste type + first case still open + within
  48 hours. Untagged reports are never merged by place (they could be a different problem). Numbers in `core/config.py`.
- **Hotspot rule**: 3+ cases at a landmark in 7 days; duplicates and not-rubbish don't count, resolved cases do.
- **Not rubbish**: rejected only when Gemini is confident (≥ 0.6). Unsure → saved and flagged for the JMB/MC.
- **Phone numbers**: only a salted hash is stored. The number stays in memory for 24 hours for the closing message
  (the same as WhatsApp's 24-hour rule); after that it is delivered with the resident's next message.
- **Dashboard and the internet**: through a tunnel only `/whatsapp` and `/health` answer.
- **PDF**: the monthly report uses the browser's "Save as PDF" (no extra library).

## 4 To do before Demo Day (updated 13 Dec for the dummy prototype)

| Who | Task | Notes |
| --- | --- | --- |
| **Stewart** | Push `main` to GitHub (section 5); delete the old `integration` branch on GitHub | |
| **Everyone** | Pull `main`, run `python run.py`, try the live demo once | README "Running the live demo" |
| **Krishanth + Stewart** | Rehearse the 2-minute demo; decide if visitors use their own phones (booth QR + hotspot) | SETUP_GUIDE "Demo Day checklist" |
| **Artyom** | Native-speaker check of the Tamil text and the BM / Chinese `not_rubbish` and `closing` messages | `bot_whatsapp/messages.py` |
| **Darv** | Accuracy test with the real Gemini model (optional for a dummy prototype, good for the report) | `ai_evaluation/evaluate.py` |
| **Kai Hong** | Optional: real landmark names in `seed/landmarks.csv` (placeholders are fine for the prototype) | |
| **Goyu, Michael** | Look over your redrawn pages and say if anything should change | map, case list, case page, monthly report |

Not needed for the dummy prototype: Twilio account and top-up, ngrok, JMB/MC phone numbers, consent text for the bot.

## 5 Git commands (tech lead)

Everything is committed on your local `main`. To publish:

```bash
git status                  # "On branch main", nothing to commit; no .env and no data/ anywhere
git push origin main
git push origin --delete integration     # the old branch on GitHub is no longer needed
```

Everyone else then updates with:

```bash
git checkout main
git pull
```
