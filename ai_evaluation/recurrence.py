"""
recurrence.py - the "returned" rule and recent-report counts.

Rule: a new report at a landmark is "returned" if a case at the same landmark
was resolved within the last 14 days. It means the rubbish came back soon after
cleanup, so the spot needs more than another cleanup.

These functions don't touch the database. They take a list of past cases
(plain dicts), so they work whatever the final schema looks like.
The tech lead only needs to fetch the cases for one landmark and pass them in.

Each past case needs these keys (rename them in CASE_KEYS if the schema differs):
    id, landmark_id, status, reported_at, resolved_at, and optionally returned
Times are datetime objects or ISO strings like "2026-11-20T09:30:00".
"""

from datetime import datetime, timedelta

RETURN_WINDOW_DAYS = 14   # from the project plan
RECENT_WINDOW_DAYS = 30   # how far back to count reports for the risk score

# If the database uses different column names, change only the right-hand side.
CASE_KEYS = {
    "id": "id",
    "landmark_id": "landmark_id",
    "status": "status",
    "reported_at": "reported_at",
    "resolved_at": "resolved_at",
    "returned": "returned",   # True/1 if the case was flagged as returned when it came in
}

RESOLVED_STATUSES = {"Resolved"}


def _time(value):
    """Accept a datetime or an ISO string; return a datetime or None."""
    if value in (None, ""):
        return None
    if isinstance(value, datetime):
        return value
    return datetime.fromisoformat(str(value))


def _get(case, key):
    return case.get(CASE_KEYS[key])


def check_returned(landmark_id, reported_at, past_cases, window_days=RETURN_WINDOW_DAYS):
    """
    Is a new report at this landmark a "returned" case?

    Returns a dict:
        {"returned": True, "previous_case_id": 12, "days_since_resolved": 5}
    or  {"returned": False, "previous_case_id": None, "days_since_resolved": None}
    """
    now = _time(reported_at)
    best = None  # the most recently resolved matching case
    for case in past_cases:
        if _get(case, "landmark_id") != landmark_id:
            continue
        if _get(case, "status") not in RESOLVED_STATUSES:
            continue
        resolved = _time(_get(case, "resolved_at"))
        if resolved is None or resolved > now:
            continue
        if now - resolved <= timedelta(days=window_days):
            if best is None or resolved > best[1]:
                best = (case, resolved)

    if best is None:
        return {"returned": False, "previous_case_id": None, "days_since_resolved": None}
    case, resolved = best
    return {
        "returned": True,
        "previous_case_id": _get(case, "id"),
        "days_since_resolved": (now - resolved).days,
    }


def recent_report_count(landmark_id, now, past_cases, window_days=RECENT_WINDOW_DAYS):
    """How many cases were reported at this landmark in the last `window_days` days."""
    now = _time(now)
    start = now - timedelta(days=window_days)
    count = 0
    for case in past_cases:
        if _get(case, "landmark_id") != landmark_id:
            continue
        reported = _time(_get(case, "reported_at"))
        if reported is not None and start <= reported <= now:
            count += 1
    return count


def times_returned(landmark_id, past_cases):
    """How many past cases at this landmark came back after a cleanup (for the dashboard and report).

    Counts cases flagged returned, or still in status Returned, so a returned case
    that was later resolved is still counted."""
    return sum(1 for c in past_cases
               if _get(c, "landmark_id") == landmark_id
               and (bool(_get(c, "returned")) or _get(c, "status") == "Returned"))
