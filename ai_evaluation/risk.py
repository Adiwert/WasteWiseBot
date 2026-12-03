"""
risk.py - health risk score for a rubbish case (0 to 100).

The dashboard sorts cases by this score, so the cases most likely to harm
residents' health get cleared first.

What raises the score:
    1. Type of rubbish        (from Gemini's label)
    2. Amount of rubbish      (from Gemini's size)
    3. Standing water visible (from Gemini; mosquito breeding)
    4. Landmark next to a drain (from the landmark list)
    5. Recurrence             (recent reports here, and whether it came back after cleanup)

!! The point values below are PLACEHOLDERS so the system works now.
!! Replace them with values backed by the literature review (Artyom),
!! and write the source next to each one. Nothing else needs to change.

Use it like this:
    from risk import risk_score
    result = risk_score(tag, near_drain=True, recent_reports=3, returned=False)
    # {"score": 75, "level": "High", "reasons": ["Drain blockage (+35)", ...]}

After the JMB/MC corrects a label on the dashboard, call risk_score again
with the corrected label.
"""

# ---- Points (PLACEHOLDERS) -----------------------

TYPE_POINTS = {
    "drain_blockage": 35,   # blocked drains hold stagnant water and cause flash floods  [source: TODO]
    "illegal_dumping": 25,  # heaps hold rainwater in containers and shelter rats        [source: TODO]
    "bulky_waste": 25,      # sofas, mattresses and tyres trap water and shelter rats     [source: TODO]
    "overflowing_bin": 20,  # attracts rats and flies                                     [source: TODO]
    "littering": 10,        # small items; some can still hold water                     [source: TODO]
    "not_rubbish": 0,
}

SIZE_POINTS = {"none": 0, "small": 0, "medium": 8, "large": 15}

STANDING_WATER_POINTS = 15  # visible standing water = likely mosquito breeding site    [source: TODO]
NEAR_DRAIN_POINTS = 15      # rubbish near a drain can be washed in and block it         [source: TODO]

RETURNED_POINTS = 10        # came back within 14 days of cleanup
RECENT_REPORT_POINTS = [    # (minimum reports in the last 30 days, points); first match wins
    (3, 10),
    (1, 5),
]

LEVELS = [(60, "High"), (30, "Medium"), (0, "Low")]  # score at or above -> level

# -----------------------------------------------------------------------------

NICE_NAMES = {
    "drain_blockage": "Drain blockage", "illegal_dumping": "Illegal dumping",
    "bulky_waste": "Bulky waste", "overflowing_bin": "Overflowing bin",
    "littering": "Littering", "not_rubbish": "Not rubbish",
}


def risk_score(tag, near_drain=False, recent_reports=0, returned=False):
    """
    tag:            the dict from tagger.py (needs "label"; "size" and
                    "standing_water" are used if present)
    near_drain:     True if the case's landmark is next to a drain (from the landmark list)
    recent_reports: reports at this landmark in the last 30 days, NOT counting this one
                    (recurrence.recent_report_count)
    returned:       True if recurrence.check_returned says it came back after cleanup

    Returns {"score": int or None, "level": str, "reasons": [str, ...]}
    """
    label = tag.get("label")

    if label == "not_rubbish":
        return {"score": 0, "level": "None", "reasons": ["Not rubbish"]}
    if label not in TYPE_POINTS:
        # "error" or a missing label: can't score until someone sets the label.
        return {"score": None, "level": "Unknown",
                "reasons": ["No label yet: set the label on the dashboard to score this case"]}

    reasons = []

    def add(points, text):
        if points:
            reasons.append(f"{text} (+{points})")
        return points

    score = add(TYPE_POINTS[label], NICE_NAMES[label])

    size = tag.get("size") or "none"
    score += add(SIZE_POINTS.get(size, 0), f"Size: {size}")

    if tag.get("standing_water"):
        score += add(STANDING_WATER_POINTS, "Standing water visible")

    # A drain blockage is already in a drain, so don't count the drain twice.
    if near_drain and label != "drain_blockage":
        score += add(NEAR_DRAIN_POINTS, "Next to a drain")

    if returned:
        score += add(RETURNED_POINTS, "Came back within 14 days of cleanup")

    for minimum, points in RECENT_REPORT_POINTS:
        if recent_reports >= minimum:
            score += add(points, f"{recent_reports} other report(s) here in 30 days")
            break

    score = max(0, min(100, score))
    level = next(name for cutoff, name in LEVELS if score >= cutoff)
    return {"score": score, "level": level, "reasons": reasons}


def max_possible_score():
    """Highest score the current points allow (for checking the scale)."""
    return min(100, max(TYPE_POINTS.values()) + max(SIZE_POINTS.values()) + STANDING_WATER_POINTS
               + NEAR_DRAIN_POINTS + RETURNED_POINTS + RECENT_REPORT_POINTS[0][1])
