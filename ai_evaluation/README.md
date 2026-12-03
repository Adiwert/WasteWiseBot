# AI tagging and evaluation

Owner: AI and evaluation role. Part of the WasteWise Desa Mentari project.

- `tagger.py` tags one rubbish photo with Google Gemini.
- `evaluate.py` measures tagging accuracy on hand-labelled photos.
- `labels.csv` holds the correct label for each test photo.
- `risk.py` gives each case a health risk score from 0 to 100.
- `recurrence.py` holds the "returned within 14 days" rule and counts recent reports.
- `test_rules.py` checks the risk score and recurrence rule (`py test_rules.py`, no key needed).

## Setup (Windows, once)

1. Install Python 3.10 or newer from python.org (tick "Add Python to PATH").
2. Open a terminal in this folder and run:
   ```
   pip install -r requirements.txt
   ```
3. Move your `.env` file into this folder. It must contain one line:
   ```
   GEMINI_API_KEY=your-key
   ```
   Check the name is `.env`, not `.env.txt`. `.env` is in `.gitignore`, so it never goes to GitHub.

## Tag one photo

```
python tagger.py "..\photos\some-folder\IMG_7980.HEIC"
```

## Measure accuracy

```
python evaluate.py
```

By default it looks for photos in `..\photos` (subfolders included). Use `--photos "path"` for another folder.

- Results go to `results.csv` and a summary to `report.md`.
- Photos already tagged are skipped next time. If you hit the free-tier daily limit, run it again later.
- After changing the prompt, use `--fresh` to tag everything again.
- `python evaluate.py --fake` tests the script without using the API.

## Labels and the labelling rule

Six labels: `illegal_dumping`, `bulky_waste`, `overflowing_bin`, `littering`, `drain_blockage`, `not_rubbish`.
Their definitions are in the `PROMPT` in `tagger.py`.

When more than one label fits a photo, use the first in this order:
drain_blockage, bulky_waste, overflowing_bin, illegal_dumping, littering, not_rubbish.

Gemini follows the same rule, so people labelling test photos must follow it too.

In `labels.csv`:

- `true_label`: the one correct label under the rule above.
- `also_acceptable`: other labels a fair person might pick, separated by `;`. The report shows a strict and a lenient accuracy.
- `notes`: anything about the photo. Rows marked CHECK were drafted and need a person to confirm.

Aim for about 100 photos across all six labels, with at least 10 per label. Don't use photos that show faces or car plates in the poster or slides.

## For teammates

The bot (or the assisted-reporting form) calls:

```python
from tagger import tag_image_bytes
result = tag_image_bytes(photo_bytes)
# {"label": "littering", "confidence": 0.82, "reason": "...", "size": "small",
#  "standing_water": False, "needs_review": False, "model": "gemini-3.8-flash"}
```

- `label` is one of the six labels, or `"error"` if tagging failed. Save the report anyway and let the JMB/MC set the label.
- `needs_review` is True when confidence is below 0.6. The dashboard should highlight these.
- Confidence is Gemini's own estimate. Use it to flag photos for review, not as a measured probability.
- Off-topic photos come back as `not_rubbish`. The bot then replies "Please send a photo of the rubbish."

## Risk score and recurrence (for the tech lead and dashboard)

When a new report comes in:

```python
from recurrence import check_returned, recent_report_count
from risk import risk_score

past = cases_at_this_landmark  # list of dicts from the database (see recurrence.py for keys)
ret = check_returned(landmark_id, reported_at, past)       # {"returned": True, "previous_case_id": 12, ...}
recent = recent_report_count(landmark_id, reported_at, past)
risk = risk_score(tag, near_drain=landmark_near_drain, recent_reports=recent, returned=ret["returned"])
# {"score": 75, "level": "High", "reasons": ["Drain blockage (+35)", "Size: large (+15)", ...]}
```

What the schema needs from the tech lead:

- On each case: `landmark_id`, `status`, `reported_at`, `resolved_at`, plus columns to store `returned`, `risk_score` and `risk_level`.
- On each landmark: `near_drain` (yes/no). The research lead fills this in when confirming the landmark list.
- If the column names differ, change only `CASE_KEYS` in `recurrence.py`.

The points in `risk.py` are **placeholders**. Replace them with values backed by the literature review, and write the source next to each one. Then run `py test_rules.py` again.

The dashboard can show `reasons` so the JMB/MC sees why a case ranks high.

## Privacy

Photos are shrunk to 1024 px and sent to Gemini. On the free tier, Google may use inputs to improve its products. Only use the team's sample photos, and switch to the paid tier before any real pilot with residents' photos.
