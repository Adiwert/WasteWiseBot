"""
core/rules.py - the duplicate rule and the hotspot rule.

Owner: tech lead (Stewart).

Like Darv's recurrence.py, these functions don't touch the database: they take plain
lists of case dicts, so they are easy to test (tests/test_rules.py) and to explain.
core/cases.py fetches the cases and calls them.

DUPLICATE RULE  (merge reports of the same rubbish)
    A new report is a duplicate of an earlier case when either:
      1. Same photo: the exact same photo file was sent in the last 7 days
         (any place - someone forwarded or re-sent it), or
      2. Same spot, same problem: the earlier case is at the same landmark, is still
         open, was reported in the last 48 hours, and has the same waste type.
         If either case has no waste type yet (no photo, AI off, or tagging failed) we
         can't tell whether it is the same problem, so we keep it as its own case
         rather than risk hiding a different problem (e.g. a blocked drain) inside
         another case.
    The duplicate keeps its own row and photo (shown in the first case's photo history)
    but is left out of the case list, the map counts, the hotspot rule and the risk
    score's "recent reports" count. When the first case is resolved, its duplicates are
    resolved too and every resident who reported it gets the closing message.

HOTSPOT RULE  (from the project plan)
    A landmark is a hotspot when it has 3 or more cases reported in the last 7 days.
    Duplicates and photos tagged "not_rubbish" don't count. Resolved cases do count:
    a spot that keeps getting dirty is a hotspot even if each case was cleared.

The numbers (48 h, 7 days, 3 cases) are in core/config.py.
"""

from datetime import datetime, timedelta

from core import config

OPEN_STATUSES = {"New", "Assigned", "Escalated", "Returned"}


def _time(value):
    if value in (None, ""):
        return None
    if isinstance(value, datetime):
        return value
    return datetime.fromisoformat(str(value))


def effective_tag(case):
    """The label to use: the JMB/MC's correction first, then Gemini's.
    Returns None when there is no usable label yet."""
    tag = case.get("final_tag") or case.get("ai_tag")
    if tag in (None, "", "error"):
        return None
    return tag


def find_duplicate(new_case, past_cases, new_photo_hashes=(), photo_index=None,
                   window_hours=None, same_photo_days=None):
    """
    new_case:         dict with id, landmark_id, created_at, ai_tag / final_tag
    past_cases:       list of earlier case dicts (id, landmark_id, created_at, status,
                      duplicate_of, ai_tag / final_tag)
    new_photo_hashes: sha256 of the new report's photo(s)
    photo_index:      {sha256: case_id} for the 'before' photos of past cases

    Returns {"duplicate_of": case_id, "reason": "..."} or None.
    """
    window_hours = config.DUPLICATE_WINDOW_HOURS if window_hours is None else window_hours
    same_photo_days = config.SAME_PHOTO_WINDOW_DAYS if same_photo_days is None else same_photo_days
    photo_index = photo_index or {}

    now = _time(new_case["created_at"])
    by_id = {c["id"]: c for c in past_cases}

    def root(case_id):
        # If the matching case is itself a duplicate, point at the first case instead.
        seen = set()
        while case_id in by_id and by_id[case_id].get("duplicate_of") and case_id not in seen:
            seen.add(case_id)
            case_id = by_id[case_id]["duplicate_of"]
        return case_id

    # Rule 1: the exact same photo.
    for photo_hash in new_photo_hashes:
        match_id = photo_index.get(photo_hash)
        if match_id is None or match_id == new_case["id"] or match_id not in by_id:
            continue
        reported = _time(by_id[match_id]["created_at"])
        if reported and timedelta(0) <= now - reported <= timedelta(days=same_photo_days):
            first = root(match_id)
            return {"duplicate_of": first, "reason": "Same photo as an earlier report"}

    # Rule 2: same spot, same problem, still open, in the last 48 hours.
    new_tag = effective_tag(new_case)
    if new_tag is None or new_tag == "not_rubbish":
        return None

    candidates = []
    for case in past_cases:
        if case["id"] >= new_case["id"]:
            continue                                  # only earlier reports
        if case.get("duplicate_of") or case["landmark_id"] != new_case["landmark_id"]:
            continue
        if case.get("status") not in OPEN_STATUSES:
            continue
        reported = _time(case["created_at"])
        if reported is None or not timedelta(0) <= now - reported <= timedelta(hours=window_hours):
            continue
        if effective_tag(case) == new_tag:
            candidates.append(case)

    if not candidates:
        return None
    first = min(candidates, key=lambda c: (c["created_at"], c["id"]))
    return {"duplicate_of": first["id"],
            "reason": f"Same place and problem as an open case reported in the last {window_hours} hours"}


def counts_for_hotspot(case):
    return not case.get("duplicate_of") and effective_tag(case) != "not_rubbish"


def hotspot_counts(cases, now=None, window_days=None):
    """{landmark_id: number of cases in the last 7 days} (duplicates and not_rubbish left out)."""
    window_days = config.HOTSPOT_WINDOW_DAYS if window_days is None else window_days
    now = _time(now) or config.now()
    start = now - timedelta(days=window_days)
    counts = {}
    for case in cases:
        if not counts_for_hotspot(case):
            continue
        reported = _time(case["created_at"])
        if reported is not None and start <= reported <= now:
            counts[case["landmark_id"]] = counts.get(case["landmark_id"], 0) + 1
    return counts


def hotspots(cases, now=None, window_days=None, min_cases=None):
    """{landmark_id: case count} for every landmark that is a hotspot right now."""
    min_cases = config.HOTSPOT_MIN_CASES if min_cases is None else min_cases
    return {lid: n for lid, n in hotspot_counts(cases, now, window_days).items() if n >= min_cases}


def became_hotspot(new_case, cases, min_cases=None, window_days=None):
    """True if this new case is the one that turned its landmark into a hotspot
    (used to send the JMB/MC one hotspot alert, not one per report)."""
    min_cases = config.HOTSPOT_MIN_CASES if min_cases is None else min_cases
    if not counts_for_hotspot(new_case):
        return False
    at = new_case["created_at"]
    with_it = hotspot_counts(cases, at, window_days).get(new_case["landmark_id"], 0)
    without = hotspot_counts([c for c in cases if c["id"] != new_case["id"]], at, window_days)
    return with_it >= min_cases and without.get(new_case["landmark_id"], 0) < min_cases
