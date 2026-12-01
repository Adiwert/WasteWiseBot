# Gemini tagging accuracy

Run on 01 Dec 2026 13:45, model: fake.
Photos tagged: 26

## Headline

- **Exact label correct:** 2/26 = 8% (target: at least 80%)
- **Correct, counting acceptable second labels:** 2/26 = 8%
- **Rubbish vs not rubbish correct:** 13/26 = 50%
- **False alarms** (no rubbish, but tagged as rubbish): 11
- **Missed reports** (rubbish, but tagged not_rubbish): 2
- **Flagged for JMB/MC review** (confidence below 0.6): 4

## By label

| Label | Photos | Correct | Accuracy |
| --- | --- | --- | --- |
| illegal_dumping | 4 | 0 | 0% |
| bulky_waste | 2 | 0 | 0% |
| overflowing_bin | 0 | 0 | n/a |
| littering | 6 | 0 | 0% |
| drain_blockage | 1 | 0 | 0% |
| not_rubbish | 13 | 2 | 15% |

## Confusion table

Rows are the correct label, columns are Gemini's label.

| correct \ Gemini | illegal_dumping | bulky_waste | overflowing_bin | littering | drain_blockage | not_rubbish |
| --- | --- | --- | --- | --- | --- | --- |
| illegal_dumping | 0 | 0 | 0 | 1 | 2 | 1 |
| bulky_waste | 1 | 0 | 0 | 0 | 1 | 0 |
| overflowing_bin | 0 | 0 | 0 | 0 | 0 | 0 |
| littering | 2 | 0 | 1 | 0 | 2 | 1 |
| drain_blockage | 1 | 0 | 0 | 0 | 0 | 0 |
| not_rubbish | 3 | 2 | 1 | 3 | 2 | 2 |

## Mistakes

| Photo | Correct | Gemini | Confidence | Gemini's reason |
| --- | --- | --- | --- | --- |
| IMG_4122.HEIC | not_rubbish | illegal_dumping | 0.69 | fake result |
| IMG_4123.HEIC | not_rubbish | littering | 0.92 | fake result |
| IMG_4124.HEIC | illegal_dumping | drain_blockage | 0.45 | fake result |
| IMG_4125.HEIC | littering | drain_blockage | 0.73 | fake result |
| IMG_4126.HEIC | littering | illegal_dumping | 0.98 | fake result |
| IMG_4127.HEIC | not_rubbish | illegal_dumping | 0.68 | fake result |
| IMG_4128.HEIC | illegal_dumping | drain_blockage | 0.85 | fake result |
| IMG_4130.HEIC | not_rubbish | bulky_waste | 0.75 | fake result |
| IMG_4136.HEIC | bulky_waste | drain_blockage | 0.55 | fake result |
| IMG_4137.HEIC | not_rubbish | overflowing_bin | 0.68 | fake result |
| IMG_4138.HEIC | not_rubbish | drain_blockage | 0.98 | fake result |
| IMG_4139.HEIC | not_rubbish | bulky_waste | 0.92 | fake result |
| IMG_4140.HEIC | not_rubbish | drain_blockage | 0.66 | fake result |
| IMG_4141.HEIC | not_rubbish | littering | 0.76 | fake result |
| IMG_7979.HEIC | drain_blockage | illegal_dumping | 0.85 | fake result |
| IMG_7980.HEIC | illegal_dumping | not_rubbish | 0.72 | fake result |
| IMG_7981.HEIC | littering | overflowing_bin | 0.51 | fake result |
| IMG_7982.HEIC | not_rubbish | illegal_dumping | 0.84 | fake result |
| IMG_7983.HEIC | littering | illegal_dumping | 0.52 | fake result |
| IMG_7984.HEIC | illegal_dumping | littering | 0.82 | fake result |
| IMG_7985.HEIC | littering | not_rubbish | 0.79 | fake result |
| IMG_7986.HEIC | littering | drain_blockage | 0.86 | fake result |
| IMG_7987.HEIC | not_rubbish | littering | 0.88 | fake result |
| IMG_7988.HEIC | bulky_waste | illegal_dumping | 0.96 | fake result |

Note: fewer than 10 test photos for illegal_dumping, bulky_waste, overflowing_bin, littering, drain_blockage, so accuracy for those labels is not reliable yet.
