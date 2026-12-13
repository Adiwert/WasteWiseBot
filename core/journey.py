"""
core/journey.py - a case's journey through the system, step by step.

Owner: tech lead (Stewart). Used by the demo screen (live, as the case moves) and by the
case page on Dashboard B, so both tell the same story:

    Report received > Photo checked > Duplicate check > Health risk > Hotspot check >
    JMB/MC alerted > JMB/MC action > Cleared and resident told

Each step is "done", "active" (happening now), "waiting", "skipped" or "stop" (the
report was merged into another case, so its journey ends there).
"""

from datetime import datetime

from core import cases, config, db, rules

SOURCE_WORDS = {"whatsapp": "on WhatsApp", "fake": "on WhatsApp (demo phone)",
                "assisted": "by the JMB/MC for a resident without a smartphone", "seed": "on WhatsApp (demo data)"}


def _time(text):
    """'21:07' for today, '10 Dec 21:07' for another day."""
    if not text:
        return ""
    moment = datetime.fromisoformat(text)
    if moment.date() == config.now().date():
        return moment.strftime("%H:%M")
    return f"{moment.day} {moment.strftime('%b %H:%M')}"


def _first(events, *actions):
    return next((e for e in events if e["action"] in actions), None)


def build(case):
    """case: a dict from cases.get_case(). Returns {"steps": [...], "complete": bool}."""
    events = case["events"]
    alert = db.query_one("SELECT created_at FROM notifications WHERE case_id = ? AND kind = 'new_case' "
                         "ORDER BY id LIMIT 1", (case["id"],))
    steps = []

    def add(key, title, state, detail="", at=None, notes=None):
        steps.append({"key": key, "title": title, "state": state, "detail": detail,
                      "time": _time(at), "notes": notes or []})

    place = case["landmark"]["name"]
    add("received", "Report received", "done",
        f"{place}, sent {SOURCE_WORDS.get(case['source'], '')}".strip(), case["created_at"])

    # Photo check
    simulated = (case["ai_model"] == "simulated")
    if not case["photo"]:
        add("photo", "Photo checked", "skipped", "No photo with this report: the JMB/MC sets the waste type")
    elif case["ai_tag"] is None:
        add("photo", "Photo checked", "active" if cases.ai_available() else "skipped",
            "Checking the photo" if cases.ai_available() else "Photo check is off: the JMB/MC sets the waste type")
    elif case["ai_tag"] == "error":
        add("photo", "Photo checked", "done", "The check failed, so the JMB/MC was asked to set the waste type",
            case["tagged_at"])
    else:
        detail = f"{cases.tag_name(case['ai_tag'])}, {(case['ai_confidence'] or 0):.0%} sure"
        reason = (case["ai_reason"] or "").replace("Simulated: ", "").strip()
        if simulated:
            reason = (reason + " " if reason else "") + "(Simulated check: no AI is called in the prototype.)"
        notes = [reason] if reason else []
        add("photo", "Photo checked", "done", detail, case["tagged_at"], notes)

    # Duplicate check
    if not case["processed_at"]:
        add("duplicate", "Duplicate check", "waiting", "Waiting for the photo check")
    elif case["duplicate_of"]:
        add("duplicate", "Duplicate check", "stop",
            f"Same rubbish as {case['duplicate_of_ref']}, so this report was added to that case",
            _first(events, "duplicate")["at"] if _first(events, "duplicate") else None,
            [case["duplicate_reason"] or ""])
        return {"steps": steps, "complete": True}
    else:
        merged = len(case["duplicates"])
        detail = "No open report of this rubbish, so it is a new case"
        notes = [f"{merged} later report{'s' if merged != 1 else ''} of the same rubbish added to this case"] if merged else []
        if case["returned"] and case["previous_case_ref"]:
            notes.append(f"Came back after {case['previous_case_ref']} was cleared")
        add("duplicate", "Duplicate check", "done", detail, case["processed_at"], notes)

    # Health risk
    if case["risk_score"] is None:
        state = "waiting" if not case["processed_at"] else "skipped"
        add("risk", "Health risk", state, "Scored once the waste type is known")
    else:
        reasons = [r for r in case["risk_reasons"] if "No label" not in r]
        add("risk", "Health risk", "done", f"{case['risk_score']} of 100, {case['risk_level'].lower()} risk",
            _first(events, "scored")["at"] if _first(events, "scored") else case["processed_at"],
            ["; ".join(reasons)] if reasons else [])

    # Hotspot check
    if not case["processed_at"]:
        add("hotspot", "Hotspot check", "waiting")
    else:
        everything = db.query("SELECT id, landmark_id, created_at, duplicate_of, ai_tag, final_tag FROM cases "
                              "WHERE id <= ?", (case["id"],))
        count = rules.hotspot_counts(everything, case["created_at"]).get(case["landmark_id"], 0)
        need = config.HOTSPOT_MIN_CASES
        if count >= need:
            detail = f"{place} has {count} cases in {config.HOTSPOT_WINDOW_DAYS} days, so it is a hotspot"
        else:
            detail = f"{count} of {need} cases at {place} this week: not a hotspot yet"
        add("hotspot", "Hotspot check", "done", detail, case["processed_at"])

    # Alert
    if alert:
        add("alert", "JMB/MC alerted", "done", "WhatsApp alert sent to the JMB/MC phone", alert["created_at"])
    elif case["processed_at"] and case["tag"] == "not_rubbish":
        add("alert", "JMB/MC alerted", "skipped", "No alert: the photo doesn't show rubbish")
    elif case["processed_at"] and case["source"] == "seed":
        add("alert", "JMB/MC alerted", "done", "Alert sent (demo data)")
    else:
        add("alert", "JMB/MC alerted", "waiting")

    # JMB/MC action
    acted = [e for e in events if e["action"] in ("assigned", "escalated", "relabelled")]
    if acted:
        add("action", "JMB/MC action", "done", "; ".join(e["detail"] for e in acted), acted[-1]["at"])
    elif case["status"] == "Resolved":
        add("action", "JMB/MC action", "skipped", "Cleared straight away")
    else:
        add("action", "JMB/MC action", "waiting", "Waiting for the JMB/MC to assign, escalate or clear it")

    # Cleared
    resolved = _first(events, "resolved")
    if case["status"] == "Resolved" and resolved:
        told = [e for e in events if e["action"] == "notified"]
        notes = [e["detail"] for e in told] or (["No message: nothing was cleared"] if case["tag"] == "not_rubbish" else [])
        add("cleared", "Cleared and resident told", "done", resolved["detail"], resolved["at"], notes)
    else:
        add("cleared", "Cleared and resident told", "waiting")

    complete = case["status"] == "Resolved"
    return {"steps": steps, "complete": complete}
