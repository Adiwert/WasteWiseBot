# Integration notes (tech lead, 10 Dec 2026)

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

## 4 To do before Demo Day

| Who | Task | Notes |
| --- | --- | --- |
| **Stewart** | Push `integration`, open a pull request into `main`, merge after the team has looked | commands in section 5 |
| **Stewart + Darv** | Friday integration (11 Dec): `python -m pytest`, then the live demo script in `docs/SETUP_GUIDE.md` | |
| **Naik** | Real Twilio sandbox + ngrok end-to-end test, JMB/MC phone alerts, top up credit (USD 20) | the code is tested with signed fake requests only |
| **Darv** | Run `evaluate.py` with the final model on ≥ 100 photos, ≥ 10 per label (now 26, no overflowing bin); fill the `[source: ]` notes in `risk.py` with Artyom | `report.md` currently says `gemini-4-hydrogen`; `.env.example` uses `gemini-3.8-flash` |
| **Goyu** | Check the fake WhatsApp inbox and twilio mode; check the map on a slow connection | |
| **Michael** | Review the new action forms and monthly report on the case pages | |
| **Kai Hong** | Replace the 6 placeholder landmarks in `seed/landmarks.csv` with the 8-10 confirmed with the JMB/MC (GPS, owner, near drain); write the consent / privacy text for the bot's first message | send the text to the tech lead to add to `messages.py` |
| **Artyom** | Native-speaker check of all Tamil text and the BM / Chinese `not_rubbish` and `closing` messages in `messages.py` | marked at the top of the file |
| **Krishanth** | Booth uses `/booth` (QR code from `TWILIO_SANDBOX_JOIN_CODE`); demo script in `docs/SETUP_GUIDE.md` | |

## 5 Git commands (tech lead)

The three merges are already committed on the local branch `integration`; the tech lead's changes are in
the working folder, ready to commit. To publish:

```bash
git status                         # on branch integration; check there is no .env and no data/ in the list
git add -A
git commit -m "Integrate all branches: SQLite database, duplicate and hotspot rules, alerts, docs, tests"
git push -u origin integration
```

Then on GitHub: **Compare & pull request** → base `main` ← `integration` → ask the team to look → **Merge**.
Afterwards everyone updates their own branch:

```bash
git checkout main
git pull
git checkout <your-branch>
git merge main
```
