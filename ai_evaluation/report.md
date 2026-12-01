# Gemini tagging accuracy

Run on 01 Dec 2026 14:28, model: gemini-4-hydrogen.
Photos tagged: 10 (16 more failed and are not counted)
First error: Gemini failed after 3 tries: 503 UNAVAILABLE. {'error': {'code': 503, 'message': 'This model is currently experiencing high demand. Spikes in demand are usually temporary. Please try again later.', 'status': 'UNAVAILABLE'}}

## Headline

- **Exact label correct:** 9/10 = 90% (target: at least 80%)
- **Correct, counting acceptable second labels:** 9/10 = 90%
- **Rubbish vs not rubbish correct:** 9/10 = 90%
- **False alarms** (no rubbish, but tagged as rubbish): 1
- **Missed reports** (rubbish, but tagged not_rubbish): 0
- **Flagged for JMB/MC review** (confidence below 0.6): 0
- **Average time per photo:** 78.5 s

## By label

| Label | Photos | Correct | Accuracy |
| --- | --- | --- | --- |
| illegal_dumping | 1 | 1 | 100% |
| bulky_waste | 0 | 0 | n/a |
| overflowing_bin | 0 | 0 | n/a |
| littering | 2 | 2 | 100% |
| drain_blockage | 0 | 0 | n/a |
| not_rubbish | 7 | 6 | 86% |

## Confusion table

Rows are the correct label, columns are Gemini's label.

| correct \ Gemini | illegal_dumping | bulky_waste | overflowing_bin | littering | drain_blockage | not_rubbish |
| --- | --- | --- | --- | --- | --- | --- |
| illegal_dumping | 1 | 0 | 0 | 0 | 0 | 0 |
| bulky_waste | 0 | 0 | 0 | 0 | 0 | 0 |
| overflowing_bin | 0 | 0 | 0 | 0 | 0 | 0 |
| littering | 0 | 0 | 0 | 2 | 0 | 0 |
| drain_blockage | 0 | 0 | 0 | 0 | 0 | 0 |
| not_rubbish | 0 | 0 | 0 | 1 | 0 | 6 |

## Mistakes

| Photo | Correct | Gemini | Confidence | Gemini's reason |
| --- | --- | --- | --- | --- |
| IMG_4127.HEIC | not_rubbish | littering | 0.75 | A pink plastic bag and a few small scraps of litter are scattered on the pavement in front of empty rubbish bins. |

Note: fewer than 10 test photos for illegal_dumping, bulky_waste, overflowing_bin, littering, drain_blockage, not_rubbish, so accuracy for those labels is not reliable yet.
