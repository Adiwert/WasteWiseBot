# Gemini tagging accuracy

Run on 09 Dec 2026 13:52, model: gemini-4-hydrogen.
Photos tagged: 26

## Headline

- **Exact label correct:** 24/26 = 92% (target: at least 80%)
- **Correct, counting acceptable second labels:** 24/26 = 92%
- **Rubbish vs not rubbish correct:** 24/26 = 92%
- **False alarms** (no rubbish, but tagged as rubbish): 2
- **Missed reports** (rubbish, but tagged not_rubbish): 0
- **Flagged for JMB/MC review** (confidence below 0.6): 0
- **Average time per photo:** 62.5 s

## By label

| Label | Photos | Correct | Accuracy |
| --- | --- | --- | --- |
| illegal_dumping | 4 | 4 | 100% |
| bulky_waste | 2 | 2 | 100% |
| overflowing_bin | 0 | 0 | n/a |
| littering | 7 | 7 | 100% |
| drain_blockage | 1 | 1 | 100% |
| not_rubbish | 12 | 10 | 83% |

## Confusion table

Rows are the correct label, columns are Gemini's label.

| correct \ Gemini | illegal_dumping | bulky_waste | overflowing_bin | littering | drain_blockage | not_rubbish |
| --- | --- | --- | --- | --- | --- | --- |
| illegal_dumping | 4 | 0 | 0 | 0 | 0 | 0 |
| bulky_waste | 0 | 2 | 0 | 0 | 0 | 0 |
| overflowing_bin | 0 | 0 | 0 | 0 | 0 | 0 |
| littering | 0 | 0 | 0 | 7 | 0 | 0 |
| drain_blockage | 0 | 0 | 0 | 0 | 1 | 0 |
| not_rubbish | 0 | 0 | 1 | 1 | 0 | 10 |

## Mistakes

| Photo | Correct | Gemini | Confidence | Gemini's reason |
| --- | --- | --- | --- | --- |
| IMG_4130.HEIC | not_rubbish | overflowing_bin | 0.85 | A blue public rubbish bin is full of plastic rubbish bags reaching up to the disposal opening. |
| IMG_4141.HEIC | not_rubbish | littering | 0.72 | Small pieces of litter and discarded cloths are scattered on the red corridor awnings in the flat airwell. |

Note: fewer than 10 test photos for illegal_dumping, bulky_waste, overflowing_bin, littering, drain_blockage, so accuracy for those labels is not reliable yet.
