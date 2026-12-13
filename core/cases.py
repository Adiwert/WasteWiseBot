"""
core/cases.py - everything that creates, reads or changes a case.

Owner: tech lead (Stewart). The bot, the assisted form and both dashboards call these
functions instead of touching the database themselves.

What happens to a new report:

    create_report()      saves the case and its photo, replies straight away
        |
    (background) Gemini tags the photo           ai_evaluation/tagger.py   (Darv)
        |
    process_case()
        1. duplicate rule  -> merged into the first case        core/rules.py   (Stewart)
        2. returned rule   -> status Returned within 14 days    ai_evaluation/recurrence.py (Darv)
        3. health risk score with the reasons                    ai_evaluation/risk.py (Darv)
        4. hotspot rule    -> one JMB/MC hotspot alert           core/rules.py   (Stewart)
        5. JMB/MC "new case" alert on WhatsApp                   core/notify.py

JMB/MC actions from Dashboard B: assign(), escalate(), relabel(), resolve().
resolve() also resolves the duplicates and sends every reporter the closing message.
"""

import hashlib
import json
import threading
import uuid
from concurrent.futures import ThreadPoolExecutor

from ai_evaluation import recurrence
from ai_evaluation.risk import NICE_NAMES, risk_score
from core import config, db, notify, rules

LABELS = ["illegal_dumping", "bulky_waste", "overflowing_bin", "littering", "drain_blockage", "not_rubbish"]
STATUSES = ["New", "Assigned", "Escalated", "Returned", "Resolved"]
OPEN_STATUSES = rules.OPEN_STATUSES
SOURCE_NAMES = {"whatsapp": "WhatsApp", "fake": "WhatsApp (fake test page)",
                "assisted": "assisted reporting (JMB/MC or block rep)", "seed": "demo data"}

# Tests (and the demo seed) can swap Gemini for a stand-in function.
tagger_override = None

_executor = ThreadPoolExecutor(max_workers=4, thread_name_prefix="tagger")
_rules_lock = threading.Lock()   # one case through the rules at a time, so two reports can't race


def ref_for(case_id):
    return f"WW-{case_id:04d}"


def tag_name(tag):
    if tag is None:
        return "Not tagged yet"
    return NICE_NAMES.get(tag, tag)


# ---------------------------------------------------------------------------
# Landmarks and reporters
# ---------------------------------------------------------------------------

def get_landmarks(active_only=True):
    sql = "SELECT * FROM landmarks" + (" WHERE active = 1" if active_only else "") + " ORDER BY number"
    return db.query(sql)


def get_landmark(landmark_id):
    return db.query_one("SELECT * FROM landmarks WHERE id = ?", (landmark_id,))


def landmark_by_number(number):
    try:
        number = int(str(number).strip())
    except ValueError:
        return None
    return db.query_one("SELECT * FROM landmarks WHERE number = ? AND active = 1", (number,))


def get_language(reporter_hash):
    row = db.query_one("SELECT language FROM reporters WHERE reporter_hash = ?", (reporter_hash,))
    return row["language"] if row else None


def set_language(reporter_hash, language):
    now = config.now_iso()
    db.execute("INSERT INTO reporters (reporter_hash, language, first_seen, last_seen) VALUES (?, ?, ?, ?) "
               "ON CONFLICT(reporter_hash) DO UPDATE SET language = excluded.language, last_seen = excluded.last_seen",
               (reporter_hash, language, now, now))


def touch_reporter(reporter_hash):
    db.execute("UPDATE reporters SET last_seen = ? WHERE reporter_hash = ?", (config.now_iso(), reporter_hash))


# ---------------------------------------------------------------------------
# Photos
# ---------------------------------------------------------------------------

def photo_extension(data):
    if data.startswith(b"\xff\xd8\xff"):
        return ".jpg"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return ".png"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return ".webp"
    return None


def _save_photo(conn, case_id, data, kind, at):
    extension = photo_extension(data)
    if extension is None:
        raise ValueError("Only JPG, PNG or WEBP photos are allowed.")
    if len(data) > config.MAX_PHOTO_BYTES:
        raise ValueError("Photo too large. Maximum size is 5 MB.")
    config.PHOTO_DIR.mkdir(parents=True, exist_ok=True)
    file_name = f"{ref_for(case_id)}_{kind}_{uuid.uuid4().hex[:6]}{extension}"
    (config.PHOTO_DIR / file_name).write_bytes(data)
    conn.execute("INSERT INTO photos (case_id, kind, file_name, sha256, created_at) VALUES (?, ?, ?, ?, ?)",
                 (case_id, kind, file_name, hashlib.sha256(data).hexdigest(), at))
    return file_name


def _event(conn, case_id, action, detail="", at=None):
    conn.execute("INSERT INTO case_events (case_id, at, action, detail) VALUES (?, ?, ?, ?)",
                 (case_id, at or config.now_iso(), action, detail))


# ---------------------------------------------------------------------------
# AI tagging
# ---------------------------------------------------------------------------

def ai_available():
    return tagger_override is not None or config.ai_enabled()


def _run_tagger(photo_bytes):
    try:
        if tagger_override is not None:
            return tagger_override(photo_bytes)
        if config.ai_mode() == "demo":
            from core.demo_ai import simulated_tag   # dummy prototype: no API key, no internet
            return simulated_tag(photo_bytes)
        from ai_evaluation.tagger import tag_image_bytes
        return tag_image_bytes(photo_bytes)
    except Exception as e:  # the tagger never raises, but an import problem could
        return {"label": "error", "confidence": 0.0, "reason": f"Tagger crashed: {e}", "size": "none",
                "standing_water": False, "needs_review": True, "model": "-"}


def start_tagging(photo_bytes):
    """Start the photo check in the background. Returns a Future, or None when it is off."""
    if not ai_available():
        return None
    return _executor.submit(_run_tagger, photo_bytes)


# ---------------------------------------------------------------------------
# Creating a case
# ---------------------------------------------------------------------------

def create_report(source, landmark_id, photo_bytes=None, description=None, reporter_hash=None,
                  language=None, tag=None, tag_future=None, created_at=None, send_alerts=True):
    """Save a new report. Returns the case (dict) straight away; tagging and the rules
    finish in the background unless a finished tag is passed in."""
    if get_landmark(landmark_id) is None:
        raise ValueError("Unknown location")
    # demo data passes an old created_at: its events then carry that time too
    event_at = created_at
    created_at = created_at or config.now_iso()

    with db.transaction() as conn:
        case_id = conn.execute(
            "INSERT INTO cases (created_at, source, reporter_hash, language, landmark_id, description) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (created_at, source, reporter_hash, language, landmark_id, description)).lastrowid
        conn.execute("UPDATE cases SET ref = ? WHERE id = ?", (ref_for(case_id), case_id))
        if photo_bytes:
            _save_photo(conn, case_id, photo_bytes, "before", created_at)
        detail = f"Reported via {SOURCE_NAMES.get(source, source)}"
        if description:
            detail += f": {description}"
        _event(conn, case_id, "reported", detail, at=created_at)

    if tag is not None:
        apply_tag(case_id, tag, send_alerts=send_alerts, at=event_at)
    else:
        future = tag_future if tag_future is not None else (start_tagging(photo_bytes) if photo_bytes else None)
        if future is None:
            process_case(case_id, send_alerts=send_alerts, at=event_at)   # nothing to wait for (no photo or AI off)
        elif future.done():
            apply_tag(case_id, future.result(), send_alerts=send_alerts)
        else:
            future.add_done_callback(lambda f: _safely(apply_tag, case_id, f.result(), send_alerts=send_alerts))
    return get_case(case_id)


def _safely(function, *args, **kwargs):
    try:
        function(*args, **kwargs)
    except Exception as e:
        print(f"WasteWise background step failed: {e}", flush=True)


def apply_tag(case_id, tag, send_alerts=True, at=None):
    label = tag.get("label")
    confidence = float(tag.get("confidence") or 0)
    with db.transaction() as conn:
        conn.execute(
            "UPDATE cases SET ai_tag = ?, ai_confidence = ?, ai_reason = ?, ai_model = ?, size = ?, "
            "standing_water = ?, needs_review = ?, tagged_at = ? WHERE id = ?",
            (label, confidence, tag.get("reason"), tag.get("model"), tag.get("size"),
             int(bool(tag.get("standing_water"))), int(bool(tag.get("needs_review")) or label == "error"),
             at or config.now_iso(), case_id))
        if label == "error":
            _event(conn, case_id, "tagged", f"AI tagging failed, please set the label: {tag.get('reason', '')}", at)
        else:
            _event(conn, case_id, "tagged", f"AI tag: {tag_name(label)} ({confidence:.0%} sure). {tag.get('reason', '')}", at)
    process_case(case_id, send_alerts=send_alerts, at=at)


# ---------------------------------------------------------------------------
# The rules: duplicate, returned, risk, hotspot, alerts
# ---------------------------------------------------------------------------

def _for_recurrence(case):
    # Darv's recurrence.py calls the report time "reported_at"; ours is created_at.
    return {**case, "reported_at": case["created_at"]}


def _risk(case, landmark, past_same_place, returned):
    recent = recurrence.recent_report_count(case["landmark_id"], case["created_at"],
                                            [_for_recurrence(c) for c in past_same_place])
    tag = {"label": rules.effective_tag(case), "size": case.get("size"),
           "standing_water": bool(case.get("standing_water"))}
    return risk_score(tag, near_drain=bool(landmark["near_drain"]), recent_reports=recent, returned=returned)


def process_case(case_id, send_alerts=True, at=None):
    with _rules_lock:
        case = db.query_one("SELECT * FROM cases WHERE id = ?", (case_id,))
        if case is None or case["processed_at"]:
            return
        past = db.query("SELECT * FROM cases WHERE id < ?", (case_id,))
        new_hashes = [p["sha256"] for p in db.query(
            "SELECT sha256 FROM photos WHERE case_id = ? AND kind = 'before'", (case_id,))]
        photo_index = {p["sha256"]: p["case_id"] for p in db.query(
            "SELECT sha256, case_id FROM photos WHERE kind = 'before' AND case_id < ? ORDER BY case_id", (case_id,))}

        # 1. Duplicate?
        duplicate = rules.find_duplicate(case, past, new_hashes, photo_index)
        if duplicate:
            first = db.query_one("SELECT * FROM cases WHERE id = ?", (duplicate["duplicate_of"],))
            with db.transaction() as conn:
                conn.execute("UPDATE cases SET duplicate_of = ?, duplicate_reason = ?, status = ?, "
                             "processed_at = ? WHERE id = ?",
                             (first["id"], duplicate["reason"], first["status"], at or config.now_iso(), case_id))
                # anything already merged into this one now points at the first case
                conn.execute("UPDATE cases SET duplicate_of = ? WHERE duplicate_of = ?", (first["id"], case_id))
                _event(conn, case_id, "duplicate", f"Merged into {first['ref']}: {duplicate['reason']}", at)
                _event(conn, first["id"], "duplicate", f"Another report of the same rubbish: {case['ref']}", at)
            return

        # 2. Returned within 14 days of a cleanup?  3. Health risk score.
        landmark = get_landmark(case["landmark_id"])
        same_place = [c for c in past if c["landmark_id"] == case["landmark_id"] and not c["duplicate_of"]]
        came_back = recurrence.check_returned(case["landmark_id"], case["created_at"],
                                              [_for_recurrence(c) for c in same_place])
        status = "Returned" if came_back["returned"] and case["status"] == "New" else case["status"]
        risk = _risk(case, landmark, same_place, came_back["returned"])
        previous = db.query_one("SELECT ref FROM cases WHERE id = ?", (came_back["previous_case_id"],)) \
            if came_back["returned"] else None

        with db.transaction() as conn:
            conn.execute("UPDATE cases SET status = ?, returned = ?, previous_case_id = ?, risk_score = ?, "
                         "risk_level = ?, risk_reasons = ?, processed_at = ? WHERE id = ?",
                         (status, int(came_back["returned"]), came_back["previous_case_id"], risk["score"],
                          risk["level"], json.dumps(risk["reasons"]), at or config.now_iso(), case_id))
            if previous:
                _event(conn, case_id, "returned",
                       f"Rubbish came back {came_back['days_since_resolved']} day(s) after {previous['ref']} was cleared", at)
            if risk["score"] is not None:
                _event(conn, case_id, "scored", f"Health risk {risk['score']}/100 ({risk['level']})", at)

        # 4. Hotspot?  5. Alerts.
        case = db.query_one("SELECT * FROM cases WHERE id = ?", (case_id,))
        all_cases = db.query("SELECT id, landmark_id, created_at, duplicate_of, ai_tag, final_tag FROM cases")
        hotspot_now = rules.became_hotspot(case, all_cases)
        count = rules.hotspot_counts(all_cases, case["created_at"]).get(case["landmark_id"], 0)
        if hotspot_now:
            db.execute("INSERT INTO case_events (case_id, at, action, detail) VALUES (?, ?, 'hotspot', ?)",
                       (case_id, at or config.now_iso(),
                        f"{landmark['name']} became a hotspot: {count} cases in {config.HOTSPOT_WINDOW_DAYS} days"))

    if send_alerts:
        _send_new_case_alerts(case, landmark, risk, previous, hotspot_now, count)


def _send_new_case_alerts(case, landmark, risk, previous, hotspot_now, count):
    tag = rules.effective_tag(case)
    if tag == "not_rubbish":
        return
    place = f"{landmark['number']}. {landmark['name']} ({landmark['owner']})"
    link = f"{config.DASHBOARD_URL}/dashboard-b/cases/{case['ref']}"
    if risk["score"] is None:
        risk_text = "Risk: not scored yet (please set the label)"
    else:
        risk_text = f"Health risk: {risk['score']}/100 ({risk['level']})"
    lines = [f"WasteWise: new case {case['ref']}", f"Place: {place}", f"Type: {tag_name(tag)}", risk_text]
    if previous:
        lines.append(f"RETURNED: came back after {previous['ref']} was cleared")
    if case["needs_review"] or tag is None:
        lines.append("Please check the label on the dashboard")
    lines.append(f"Open: {link}")
    notify.alert_jmb("new_case", "\n".join(lines), case_id=case["id"], landmark_id=landmark["id"])

    if hotspot_now:
        notify.alert_jmb("hotspot",
                         f"WasteWise HOTSPOT: {place} has {count} cases in the last {config.HOTSPOT_WINDOW_DAYS} days.\n"
                         f"It may need more than another cleanup (bin, signage or council action).\n"
                         f"Map: {config.DASHBOARD_URL}/dashboard/map",
                         case_id=case["id"], landmark_id=landmark["id"])


def recompute_risk(case_id):
    """Run the risk score again, e.g. after the JMB/MC corrects the label."""
    case = db.query_one("SELECT * FROM cases WHERE id = ?", (case_id,))
    if case is None or case["duplicate_of"]:
        return
    landmark = get_landmark(case["landmark_id"])
    same_place = db.query("SELECT * FROM cases WHERE id < ? AND landmark_id = ? AND duplicate_of IS NULL",
                          (case_id, case["landmark_id"]))
    risk = _risk(case, landmark, same_place, bool(case["returned"]))
    with db.transaction() as conn:
        conn.execute("UPDATE cases SET risk_score = ?, risk_level = ?, risk_reasons = ? WHERE id = ?",
                     (risk["score"], risk["level"], json.dumps(risk["reasons"]), case_id))
        if risk["score"] is not None:
            _event(conn, case_id, "scored", f"Health risk {risk['score']}/100 ({risk['level']})")


# ---------------------------------------------------------------------------
# JMB/MC actions (Dashboard B)
# ---------------------------------------------------------------------------

def _require_open(case):
    if case is None:
        raise LookupError("Case not found")
    if case["duplicate_of"]:
        raise ValueError(f"This report was merged into {case['duplicate_of_ref']}. Update that case instead.")
    if case["status"] == "Resolved":
        raise ValueError("This case is already resolved.")


def _set_status(conn, case_id, status):
    """Change a case's status, and its duplicates' too."""
    conn.execute("UPDATE cases SET status = ? WHERE id = ? OR duplicate_of = ?", (status, case_id, case_id))


def assign(key, team):
    case = get_case(key)
    _require_open(case)
    team = (team or "").strip()[:80]
    if not team:
        raise ValueError("Please say who will clear it (e.g. cleaning contractor).")
    with db.transaction() as conn:
        _set_status(conn, case["id"], "Assigned")
        conn.execute("UPDATE cases SET assigned_to = ? WHERE id = ?", (team, case["id"]))
        _event(conn, case["id"], "assigned", f"Assigned to {team}")


def escalate(key, note=""):
    case = get_case(key)
    _require_open(case)
    note = (note or "").strip()[:300]
    with db.transaction() as conn:
        _set_status(conn, case["id"], "Escalated")
        conn.execute("UPDATE cases SET escalation_note = ? WHERE id = ?", (note, case["id"]))
        _event(conn, case["id"], "escalated", "Escalated to MBPJ (council)" + (f": {note}" if note else ""))


def relabel(key, label):
    case = get_case(key)
    if case is None:
        raise LookupError("Case not found")
    if label not in LABELS:
        raise ValueError("Unknown waste type")
    if label == case["tag"]:
        return
    with db.transaction() as conn:
        conn.execute("UPDATE cases SET final_tag = ?, needs_review = 0 WHERE id = ?", (label, case["id"]))
        _event(conn, case["id"], "relabelled",
               f"Label set by JMB/MC: {tag_name(case['tag'])} -> {tag_name(label)}")
    recompute_risk(case["id"])


def resolve(key, after_photo_bytes, label=None):
    """Close a case with an after-photo. Duplicates close too; every reporter is told."""
    case = get_case(key)
    _require_open(case)
    not_rubbish = (label or case["tag"]) == "not_rubbish"
    if not after_photo_bytes and not not_rubbish:
        raise ValueError("Please add an after-photo of the cleaned spot.")
    if label and label != case["tag"]:
        relabel(case["id"], label)
    now = config.now_iso()
    with db.transaction() as conn:
        if after_photo_bytes:
            _save_photo(conn, case["id"], after_photo_bytes, "after", now)
        _set_status(conn, case["id"], "Resolved")
        conn.execute("UPDATE cases SET resolved_at = ? WHERE id = ? OR duplicate_of = ?", (now, case["id"], case["id"]))
        _event(conn, case["id"], "resolved", "Closed by JMB/MC: not a rubbish problem" if not_rubbish
               else "Resolved by JMB/MC with an after-photo")
    if not not_rubbish:   # nothing was cleared, so no "it has been cleared" message
        _send_closing_messages(get_case(case["id"]))


def _send_closing_messages(case):
    from bot_whatsapp.messages import MESSAGES   # imported here: the bot imports this module too

    reporters = {}
    for row in [case] + db.query("SELECT * FROM cases WHERE duplicate_of = ?", (case["id"],)):
        if row["reporter_hash"] and row["reporter_hash"] not in reporters:
            reporters[row["reporter_hash"]] = row
    for reporter_hash, row in reporters.items():
        language = get_language(reporter_hash) or row["language"] or "en"
        body = MESSAGES["closing"].get(language, MESSAGES["closing"]["en"]).format(
            report_id=row["ref"], location=case["landmark"]["name"])
        result = notify.message_resident(reporter_hash, "closing", body, case_id=row["id"])
        db.execute("INSERT INTO case_events (case_id, at, action, detail) VALUES (?, ?, 'notified', ?)",
                   (case["id"], config.now_iso(),
                    f"Closing message to the resident who reported {row['ref']}"
                    + (" (sent on their next message)" if result == "pending" else "")))


# ---------------------------------------------------------------------------
# Reading cases (dashboards, map, monthly report, API)
# ---------------------------------------------------------------------------

def _decorate(case, landmarks=None):
    """Add the handy fields every page uses."""
    landmark = (landmarks or {}).get(case["landmark_id"]) or get_landmark(case["landmark_id"])
    case["landmark"] = landmark
    case["landmark_name"] = landmark["name"] if landmark else "-"
    case["tag"] = rules.effective_tag(case)
    case["tag_name"] = tag_name(case["tag"])
    case["risk_reasons"] = json.loads(case["risk_reasons"]) if case.get("risk_reasons") else []
    case["needs_check"] = case["final_tag"] is None and (
        bool(case["needs_review"]) or case["ai_tag"] == "error" or case["tag"] is None)
    case["is_open"] = case["status"] in OPEN_STATUSES
    return case


def _find_id(key):
    text = str(key).strip().upper()
    if text.startswith("WW-"):
        text = text[3:]
    try:
        return int(text)
    except ValueError:
        return None


def get_case(key):
    """key: 7, '7' or 'WW-0007'. Returns the case with its photos, history and duplicates."""
    case_id = _find_id(key)
    case = db.query_one("SELECT * FROM cases WHERE id = ?", (case_id,)) if case_id else None
    if case is None:
        return None
    _decorate(case)
    case["duplicates"] = db.query("SELECT id, ref, created_at, source FROM cases WHERE duplicate_of = ? ORDER BY id",
                                  (case["id"],))
    ids = [case["id"]] + [d["id"] for d in case["duplicates"]]
    marks = ",".join("?" * len(ids))
    case["photos"] = db.query(
        f"SELECT p.*, c.ref FROM photos p JOIN cases c ON c.id = p.case_id WHERE p.case_id IN ({marks}) "
        "ORDER BY p.kind DESC, p.id", ids)   # 'before' photos first, then 'after'
    case["events"] = db.query("SELECT * FROM case_events WHERE case_id = ? ORDER BY at, id", (case["id"],))
    case["duplicate_of_ref"] = ref_for(case["duplicate_of"]) if case["duplicate_of"] else None
    case["previous_case_ref"] = ref_for(case["previous_case_id"]) if case["previous_case_id"] else None
    before = [p for p in case["photos"] if p["kind"] == "before" and p["case_id"] == case["id"]]
    case["photo"] = before[0]["file_name"] if before else None
    return case


def list_cases(status=None, landmark_id=None, tag=None, review_only=False, include_duplicates=False,
               sort="risk", month=None):
    """Cases for the case list, sorted by health risk (highest first) unless sort='newest'."""
    sql = ("SELECT c.*, (SELECT file_name FROM photos p WHERE p.case_id = c.id AND p.kind = 'before' "
           "ORDER BY p.id LIMIT 1) AS photo, "
           "(SELECT COUNT(*) FROM cases d WHERE d.duplicate_of = c.id) AS duplicate_count FROM cases c WHERE 1 = 1")
    params = []
    if not include_duplicates:
        sql += " AND c.duplicate_of IS NULL"
    if status:
        sql += " AND c.status = ?"
        params.append(status)
    if landmark_id:
        sql += " AND c.landmark_id = ?"
        params.append(int(landmark_id))
    if month:
        sql += " AND c.created_at LIKE ?"
        params.append(f"{month}%")
    landmarks = {l["id"]: l for l in get_landmarks(active_only=False)}
    cases = [_decorate(c, landmarks) for c in db.query(sql, params)]
    if tag:
        cases = [c for c in cases if (c["tag"] or "untagged") == tag]
    if review_only:
        cases = [c for c in cases if c["needs_check"]]
    cases.sort(key=lambda c: c["created_at"], reverse=True)          # newest first ...
    if sort != "newest":
        # ... then open cases before resolved ones, highest health risk first, unscored last.
        # (Python's sort keeps the newest-first order between cases with the same score.)
        cases.sort(key=lambda c: (not c["is_open"], -(c["risk_score"] if c["risk_score"] is not None else -1)))
    return cases


def all_cases():
    """Every case row (duplicates included), for the map and the rules."""
    return db.query("SELECT * FROM cases ORDER BY id")


def current_hotspots():
    """{landmark_id: cases in the last 7 days} for landmarks that are hotspots now."""
    return rules.hotspots(db.query("SELECT id, landmark_id, created_at, duplicate_of, ai_tag, final_tag FROM cases"))


def hours_to_clear(case):
    from datetime import datetime
    if not case.get("resolved_at"):
        return None
    delta = datetime.fromisoformat(case["resolved_at"]) - datetime.fromisoformat(case["created_at"])
    return delta.total_seconds() / 3600
