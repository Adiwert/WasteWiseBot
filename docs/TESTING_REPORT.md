# Integration testing report

Tech lead task: *full system integration testing and resolving technical issues* (due 11 Dec 2026).
First run on 10 Dec 2026 (all four branches merged). Updated 13 Dec 2026 on `main` for the dummy prototype
and the new interface. Python 3.13 (cloud) and 3.10 (the laptop's Linux shell).

## 1 Automated tests: 75 passed, 0 failed

`python -m pytest` (about 3 seconds, no API keys needed: Gemini and Twilio are replaced by fakes).

| File | Tests | What it checks |
| --- | --- | --- |
| `tests/test_rules.py` | 18 | Duplicate rule (same photo, same place + type in 48 h, open cases only, untagged kept apart, picks the first case) and hotspot rule (3 in 7 days, duplicates / not-rubbish / old cases left out, one alert) |
| `tests/test_bot.py` | 15 | Language menu, all 4 languages, off-topic reply, landmark list from the database, invalid number, cancel / NO, wrong file type, photo over 5 MB, not-rubbish photo turned away when Gemini is sure and kept when unsure, photo sent before choosing a language, JMB/MC `status`, **no phone number anywhere in the database** |
| `tests/test_workflow.py` | 16 | Duplicate merged (one alert, both photos in history), same photo re-sent, hotspot + single hotspot alert, closing message to every reporter in their own language, pending closing message delivered on the next message, returned within 14 days, assign / escalate / correct label (risk re-scored), resolved cases locked, after-photo required, assisted report with and without photo, Gemini slower than the reply, AI switched off, stats endpoint, not-rubbish case closed without an after-photo or a "cleared" message |
| `tests/test_demo.py` | 11 | Public website mode (pages open from the internet, test pages hidden, no photo uploads, stand-in after-photo). Simulated photo check works with no API key and answers like the real tagger, sample photos, the case journey from report to "cleared and resident told", JMB/MC phone buttons (assign, clear, refused on a cleared case), the closing message on the resident's phone, a merged report's journey stopping at the duplicate check, pretend numbers only, Start over, demo data on a brand-new database |
| `tests/test_pages_and_whatsapp.py` | 15 | Every page and API loads with demo data, case list sorted by risk, booth QR code, Twilio webhook (signed message, bad signature, other account, full report with a photo, retried message answered once, URL rebuilt from tunnel headers, photos only from api.twilio.com), dashboard hidden from the tunnel but open on the local network, and Darv's `ai_evaluation/test_rules.py` (17 checks) |

## 2 End-to-end runs in a real browser

**Live demo screen (13 Dec)**, headless Chrome at 1500 × 980 and 1180 wide:

| Step | Result |
| --- | --- |
| Resident phone: `hi`, tap English, clip, sample photo, tap Playground, tap Yes | Case WW-0011 created; reply with the case number; phone locks after 5 s ✔ |
| Middle column | Journey lights up: photo checked (simulated, 93%), new case, risk 65 high, Playground hotspot, JMB/MC alerted ✔ |
| JMB/MC phone | Alert on the lock screen; tap opens the chat with Assign / Escalate / Mark as cleared ✔ |
| Tap Mark as cleared | "Done" message on the JMB/MC phone, buttons locked, after-photo shown, journey complete ✔ |
| Resident phone | Closing message on the lock screen ✔ |
| Case list, case page, map, monthly report, assisted form, booth, resident-only page | Render with no JavaScript errors ✔ |

**Earlier run (10 Dec)** with the older fake WhatsApp page:

| Step | Result |
| --- | --- |
| Fake WhatsApp: `hi` → `3` (中文) → photo → `2` (Block B) → `是` | Reply in Chinese with report number WW-0011 ✔ |
| Switch to "JMB/MC phone (alerts)" | Alert received: case, place, type, risk, "RETURNED" (Block B was cleared 7 days earlier), link ✔ |
| Case page: assign to "Cleaning contractor", close with an after-photo | Status Assigned, then Resolved; before and after photos shown ✔ |
| Back to the resident's chat | Closing message in Chinese ✔ |
| Assisted report form, no photo | WW-0012 created, asks for a label ✔ |
| Live map | Playground shows as a red hotspot pin; popup shows 3 cases in 7 days, owner MBPJ, next to a drain ✔ |
| Case list, case page, monthly report, booth screen | Render correctly, no JavaScript errors ✔ |

## 3 Issues found and fixed during integration

| # | Issue | Fix |
| --- | --- | --- |
| 1 | Each branch stored reports differently (JSON files, sample data); no shared database | SQLite schema (`core/schema.sql`) and one service layer (`core/cases.py`) used by every module |
| 2 | Three separate dev servers; the Twilio adapter imported `from main import chat`, which only worked from inside its folder | One app (`app.py`, `python run.py`) with every module as a router |
| 3 | Risk score was called without the drain, recent-report and returned inputs | Full inputs from the landmark list and the recurrence rule |
| 4 | Duplicate and hotspot rules missing; hotspots were hard-coded in sample data | `core/rules.py` with tests |
| 5 | "Returned" status never set | Recurrence rule wired into the pipeline |
| 6 | No JMB/MC alerts or resident closing messages | `core/notify.py` (Twilio queue at 1 message / 3 s, demo inbox on the fake page, pending delivery after 24 h) |
| 7 | Tamil missing (plan: 4 languages) | Added; needs a native speaker check |
| 8 | Photos that aren't rubbish were saved as cases | Bot turns them away when Gemini is sure; unsure ones go to the JMB/MC |
| 9 | Raw phone numbers used as conversation keys | Salted hash everywhere; numbers never written to disk |
| 10 | Through ngrok the whole dashboard (photos, cases) would be public | Only `/whatsapp` and `/health` answer through a tunnel |
| 11 | Twilio signature check needed the exact URL in `.env`, which changes with each free ngrok URL | URL rebuilt from the tunnel's headers (`.env` value still wins) |
| 12 | Hotspot pin hidden under the map legend | Map keeps room for the legend when it zooms to the pins |
| 13 | Server text put into the assisted form result as HTML | Escaped |
| 14 | `__pycache__` files committed, no root `.gitignore` | Removed and ignored; `.env`, `data/` and the team photo folder ignored |
| 15 | Reply buttons in the phone chat squashed and covered (flex items with overflow shrink) | Chat items no longer shrink |
| 16 | Demo cases showed today's time on some journey steps | Steps use the report's own time; other days show the date |
| 17 | Case number wrapped inside the ticket stub at narrow widths | Fixed width, no wrapping |

## 4 Not covered yet

The prototype deliberately simulates the phones and the photo check, so these are out of scope for Demo Day.
They matter only if the team later connects the real services.

| What | Why not | Who / when |
| --- | --- | --- |
| Real Gemini tagging inside the app | no API key in the test environment; the tagger itself was tested by Darv (92% on 26 photos) | Darv: run `python run.py` with the key and send 5 photos |
| Real WhatsApp through the Twilio sandbox and ngrok | no Twilio account in the test environment; the webhook was tested with correctly signed requests | Naik: Friday integration 11 Dec |
| JMB/MC alerts on a real phone | as above | Naik |
| Map tiles | the test environment has no access to OpenStreetMap; pins and popups were checked | anyone, on a normal connection |

## 5 Success indicators (project plan) and how to measure them now

| Indicator | Target | How | Now |
| --- | --- | --- | --- |
| Functional test cases pass | ≥ 90% | `python -m pytest` | 75 / 75 = 100% |
| Classification accuracy | ≥ 20 labelled images | `ai_evaluation/evaluate.py` → `report.md` | 26 photos, 92% (re-run on ≥ 100 with the final model) |
| Data completeness | ≥ 90% of valid reports with all fields | `/api/stats` → `data_completeness` | 100% in tests and demo data |
| Hotspots grouped correctly | repeated reports at a landmark | `tests/test_rules.py`, map | passing |
| Case tracking | users can update and retrieve statuses | `tests/test_workflow.py` | passing |
| Time to clear, recurrence rate, reports per week | measured | monthly report, `/api/stats` | available |
| Usability | questionnaire / interview | Kai Hong's feedback form | to do |
