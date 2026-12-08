# fake data for now, so the pages have something to show.
# landmarks use the same 6 names as the bot so reports land on the right pin.
# gps spots are just guesses inside desa mentari, the research team will send the real ones

from datetime import datetime, timedelta

LANDMARKS = [
    {"id": 1, "number": 1, "name": "Block A", "lat": 3.0815, "lng": 101.617, "owner": "JMB/MC", "near_drain": False},
    {"id": 2, "number": 2, "name": "Block B", "lat": 3.0808, "lng": 101.619, "owner": "JMB/MC", "near_drain": False},
    {"id": 3, "number": 3, "name": "Playground", "lat": 3.0796, "lng": 101.6165, "owner": "MBPJ", "near_drain": True},
    {"id": 4, "number": 4, "name": "Main Entrance", "lat": 3.0786, "lng": 101.6185, "owner": "MBPJ", "near_drain": True},
    {"id": 5, "number": 5, "name": "Community Hall", "lat": 3.0812, "lng": 101.6215, "owner": "JMB/MC", "near_drain": False},
    {"id": 6, "number": 6, "name": "Waste Collection Area", "lat": 3.082, "lng": 101.6195, "owner": "JMB/MC", "near_drain": False},
]

_now = datetime.now()


def _days_ago(days):
    return (_now - timedelta(days=days)).isoformat(timespec="minutes")


def _case(id, days, source, reporter_hash, landmark_id, ai_tag, confidence, size, standing_water,
          risk_score, risk_level, status, duplicate_of=None, resolved_days_ago=None):
    return {
        "id": id,
        "created_at": _days_ago(days),
        "source": source,
        "reporter_hash": reporter_hash,
        "landmark_id": landmark_id,
        "photo_path": None,
        "ai_tag": ai_tag,
        "ai_confidence": confidence,
        "needs_review": ai_tag == "error" or (confidence is not None and confidence < 0.6),
        "size": size,
        "standing_water": standing_water,
        "final_tag": None,
        "risk_score": risk_score,
        "risk_level": risk_level,
        "status": status,
        "duplicate_of": duplicate_of,
        "resolved_at": _days_ago(resolved_days_ago) if resolved_days_ago is not None else None,
        "after_photo_path": None,
    }


CASES = [
    _case(1, 1, "whatsapp", "fakehash01", 3, "drain_blockage", 0.92, "large", True, 75, "High", "New"),
    _case(2, 2, "fake", "fakehash02", 3, "illegal_dumping", 0.81, "medium", False, 53, "Medium", "Assigned"),
    _case(3, 3, "whatsapp", "fakehash03", 3, "bulky_waste", 0.88, "large", False, 55, "Medium", "Escalated"),
    _case(4, 1, "whatsapp", "fakehash01", 3, "drain_blockage", 0.90, "large", True, 75, "High", "New", duplicate_of=1),
    _case(5, 0, "assisted", None, 1, None, None, None, None, None, "Unknown", "New"),
    _case(6, 4, "whatsapp", "fakehash04", 5, "overflowing_bin", 0.55, "medium", False, 28, "Low", "New"),
    _case(7, 10, "whatsapp", "fakehash05", 4, "littering", 0.77, "small", False, 10, "Low", "Resolved", resolved_days_ago=8),
    _case(8, 2, "whatsapp", "fakehash05", 4, "littering", 0.74, "small", False, 25, "Low", "Returned"),
    _case(9, 0, "fake", "fakehash06", 6, "error", 0.0, "none", False, None, "Unknown", "New"),
]


def get_hotspot_landmark_ids():
    # pretend landmark 3 is a hotspot. the real rule (3+ cases in 7 days) is the tech lead's
    return {3}
