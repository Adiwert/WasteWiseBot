# Technical materials, resources and budget

Tech lead deliverable (Stewart). Supports the project plan's "Materials and resources" section (10%) and the
Demo Day *feasibility* and *sustainability* criteria. Prices were checked in December 2026; they change, so
check the linked pages again before paying for anything.

Exchange rate used: **USD 1 ≈ RM 4.1** (USD/MYR was 4.06 on 30 Oct 2026, [Trading Economics](https://tradingeconomics.com/malaysia/currency)).

## 1 Hardware

| Item | Purpose | Source | Cost |
| --- | --- | --- | --- |
| 1 laptop (Windows or macOS) | runs the whole system: app, database, photos | team member's own | RM 0 |
| 2-3 smartphones with WhatsApp | testing as residents and as the JMB/MC phone | team members' own | RM 0 |
| Mobile hotspot | backup internet at the booth | team member's phone plan | RM 0 |
| Booth screen (optional) | shows `/booth`: QR code + live map | borrow / laptop screen | RM 0 |

No cameras, sensors or servers: residents use phones they already have (a key feasibility point).

## 2 Software (all free and open source)

| Software | Version tested | Licence | Used for |
| --- | --- | --- | --- |
| Python | 3.13 (3.10+ works) | PSF | everything |
| FastAPI + Uvicorn | 0.166 / 0.54 | MIT / BSD-3 | web app and server |
| SQLite | built into Python | public domain | database (`data/wastewise.db`) |
| Leaflet | 1.9.4 (in `dashboard_a/static/leaflet`) | BSD-2 | live map |
| OpenStreetMap tiles | - | ODbL, attribution shown on the map | map background |
| twilio (Python) | 9.14 | MIT | WhatsApp webhook and messages |
| google-genai | 3.9 | Apache-2.0 | Gemini tagging |
| Pillow, pillow-heif | 13.0 / 1.9 | MIT-CMU / BSD-3 | opening and shrinking photos (incl. iPhone HEIC) |
| qrcode | 8.2 | BSD | booth QR code |
| Barlow, Barlow Semi Condensed | 5.3 (Fontsource) | SIL Open Font License 1.1 | interface type, stored in `web/static/fonts` |
| pytest, httpx | 9.1 / 0.29 | MIT / BSD-3 | automated tests |
| Git + GitHub | - | free plan | version control, one branch per member |
| ngrok or Cloudflare Tunnel | - | free plan | public HTTPS address for Twilio |
| VS Code, DB Browser for SQLite | - | free | editing, looking inside the database |

Exact list: `requirements.txt`.

## 3 Online services and accounts

| Service | Account | What we use | Cost model |
| --- | --- | --- | --- |
| Google Gemini API ([AI Studio](https://aistudio.google.com/apikey)) | AI lead | photo tagging, model `gemini-3.8-flash` (set in `.env`) | free tier available; paid per token |
| Twilio WhatsApp sandbox | bot lead | receive reports, send replies, alerts, closing messages | trial credit, then per message |
| ngrok / Cloudflare | bot lead | tunnel to the laptop | free |
| GitHub | tech lead | repository `woopaaaa/WasteWiseBot` | free |

API keys are kept only in `.env` (never committed). One person owns each account and shares access, not passwords.

## 4 Data resources

| Resource | Where | Owner |
| --- | --- | --- |
| Landmark list (8-10 places, owner JMB/MC or MBPJ, near a drain) | `seed/landmarks.csv` | Kai Hong (confirm with JMB/MC) |
| Sample photos from the Week 3 site visit | `seed/photos/` (demo data), team photo folder (accuracy test, not in git) | team |
| Labelled test photos (target 100, at least 10 per label) | `ai_evaluation/labels.csv` | Darv |
| Health risk weights and sources | `ai_evaluation/risk.py` (`[source: ]` notes) | Darv + Artyom |
| Bot messages in 4 languages | `bot_whatsapp/messages.py` | Artyom (translations) |

## 5 Running costs

### Gemini (per photo)

[Gemini API pricing](https://ai.google.dev/gemini-api/docs/pricing) lists a **free tier** for Gemini Flash
models and, for Gemini 3.5 Flash, a paid rate of **USD 1.50 per million input tokens** and **USD 9.00 per million
output tokens**. Check the page for the exact rate of the model in `.env`. Estimate per photo (photo shrunk to
1024 px + prompt ≈ 1,500 input tokens; answer including thinking ≈ 500 output tokens):

1,500 × 1.50 / 1,000,000 + 500 × 9.00 / 1,000,000 ≈ **USD 0.007 ≈ RM 0.03 per photo**

| Use | Photos | Paid tier | Free tier |
| --- | --- | --- | --- |
| Accuracy test (100 labelled photos, run twice) | 200 | ~RM 6 | RM 0 |
| Demo Day (visitors + team) | ~150 | ~RM 5 | RM 0 |
| One month pilot (~30 reports a week) | ~130 | ~RM 4 | RM 0 |

On the free tier Google may use the photos to improve its products (paid tier: not used), and daily limits
apply. Fine for sample photos; use the paid tier for any pilot with residents' real photos.

### Twilio WhatsApp (per report)

[Twilio's WhatsApp pricing](https://www.twilio.com/whatsapp/pricing) is **USD 0.005 per message, inbound or
outbound** (page dated September 2026). One report through the bot:

| Messages | First-time user | Returning user |
| --- | --- | --- |
| hi → language menu → choice → welcome | 4 | 0 |
| photo → place list → number → confirm → YES → report number | 6 | 6 |
| JMB/MC alert (per JMB/MC phone) | 1 | 1 |
| closing message | 1 | 1 |
| **Total** | **12 ≈ USD 0.06 ≈ RM 0.25** | **8 ≈ USD 0.04 ≈ RM 0.16** |

| Use | Estimate |
| --- | --- |
| Development | RM 0: use the fake WhatsApp page (no Twilio messages at all) and `WASTEWISE_REPLY_MODE=log` |
| Friday integration tests (~50 messages a week) | ~RM 1 a week |
| Demo Day (~100 first-time visitor reports + team) | ~USD 7.50 ≈ RM 31 |
| **Recommended top-up before Demo Day** | **USD 20 ≈ RM 82** (covers Demo Day with room for retries) |

For a real pilot beyond the sandbox, the JMB/MC would need its own WhatsApp Business sender, and Meta's own
per-message fees then apply on top of Twilio's. Reports from residents get service replies, and from 1 October 2026
each WhatsApp Business number gets 1,000 free service messages a month; utility template messages to Malaysia
numbers cost around RM 0.06-0.07 each ([AiSensy](https://m.aisensy.com/blog/best-whatsapp-api-providers-malaysia/);
Meta's [pricing page](https://developers.facebook.com/docs/whatsapp/pricing) has the official rate card). Check Meta's current rate card before a pilot.

## 6 Budget

| Item | Plan (Oct) | This estimate | Who pays |
| --- | --- | --- | --- |
| Team devices, open-source software, GitHub, tunnel | RM 0 | RM 0 | - |
| AI API usage (Gemini) | RM 0-20 | RM 0 (free tier) to RM 15 (paid) | split by team |
| WhatsApp credits (Twilio top-up) | RM 0-100 | RM 82 (USD 20) | split by team |
| Poster and printed materials | RM 40-60 | RM 40-60 (team's printing quote) | split by team |
| QR code and booth materials | RM 10-20 | RM 10-20 | split by team |
| **Total** | **RM 50-200** | **RM 132-177** | ~RM 17-22 each (8 members) |

**The Demo Day prototype runs at RM 0 for software**: phones, messages and the photo check are simulated on the
laptop, so the Gemini and Twilio lines above are only needed if the team connects the real services later. The
printing lines still apply.

### Running cost after handover (sustainability)

| Item | Per month |
| --- | --- |
| Gemini (~130 photos, paid tier) | ~RM 4 |
| Twilio (~130 reports × ~9 messages) | ~RM 24 |
| Meta service messages | RM 0 within 1,000 free service messages |
| Laptop / hosting | RM 0 on an existing JMB/MC office computer |
| **Total** | **about RM 30 a month** for ~30 reports a week |

## 7 Assumptions and limits

- Token counts per photo are estimates; Darv's `ai_evaluation/results.csv` records the real time per photo,
  and the Google AI Studio usage page shows the real tokens after the accuracy run.
- Twilio sandbox numbers can't be used for a real launch, and sandbox users must re-join every 3 days.
- Message counts assume one JMB/MC alert phone; each extra phone adds one message per new case.
- Printing costs are the team's own estimates from the project plan.
