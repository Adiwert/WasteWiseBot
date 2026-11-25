"""
!!! TEMPORARY SAMPLE DATA - Dashboard A only !!!

Everything in this file is fake and will be replaced:
- LANDMARKS     -> real list from the Research and co-design person
- CASES         -> real database (schema owned by the tech lead)
- get_hotspot_landmark_ids() -> tech lead's real hotspot function

Field names follow our draft schema guess. When the real schema arrives,
only this file (and the small functions that read it) should need changing.
All coordinates are placeholders spread inside the Desa Mentari area (PJS 6, centre about
3.0796, 101.6175 from OpenStreetMap) - NOT the real landmark spots.
"""

from datetime import datetime, timedelta

# owner: "JMB/MC" (strata land) or "MBPJ" (council roads, drains, open land)
LANDMARKS = [
    {"id": 1, "number": 1, "name": "Bin centre near Block 1", "lat": 3.0815, "lng": 101.617, "owner": "JMB/MC"},
    {"id": 2, "number": 2, "name": "Car park behind Block 2", "lat": 3.0808, "lng": 101.619, "owner": "JMB/MC"},
    {"id": 3, "number": 3, "name": "Drain along main road", "lat": 3.0796, "lng": 101.6165, "owner": "MBPJ"},
    {"id": 4, "number": 4, "name": "Open land near playground", "lat": 3.0786, "lng": 101.6185, "owner": "MBPJ"},
    {"id": 5, "number": 5, "name": "Bin centre near Block 5", "lat": 3.0812, "lng": 101.6215, "owner": "JMB/MC"},
    {"id": 6, "number": 6, "name": "Bus stop on main road", "lat": 3.078, "lng": 101.62, "owner": "MBPJ"},
    {"id": 7, "number": 7, "name": "Back lane near shops", "lat": 3.0795, "lng": 101.623, "owner": "MBPJ"},
    {"id": 8, "number": 8, "name": "Staircase area Block 8", "lat": 3.082, "lng": 101.6195, "owner": "JMB/MC"},
]

_now = datetime.now()


def _days_ago(days):
    return (_now - timedelta(days=days)).isoformat(timespec="minutes")


# source: "whatsapp" / "fake" / "assisted". reporter_hash is a fake hash, never a phone number.
# Some cases have ai_tag / risk_score = None on purpose (e.g. Gemini was down),
# so our pages are tested with missing values.
CASES = [
    {"id": 1, "created_at": _days_ago(1), "source": "whatsapp", "reporter_hash": "fakehash01", "landmark_id": 3,
     "photo_path": None, "ai_tag": "drain blockage", "final_tag": "drain blockage", "risk_score": 9,
     "status": "New", "duplicate_of": None, "resolved_at": None, "after_photo_path": None},
    {"id": 2, "created_at": _days_ago(2), "source": "fake", "reporter_hash": "fakehash02", "landmark_id": 3,
     "photo_path": None, "ai_tag": "illegal dumping", "final_tag": "illegal dumping", "risk_score": 8,
     "status": "Assigned", "duplicate_of": None, "resolved_at": None, "after_photo_path": None},
    {"id": 3, "created_at": _days_ago(3), "source": "whatsapp", "reporter_hash": "fakehash03", "landmark_id": 3,
     "photo_path": None, "ai_tag": "bulky waste", "final_tag": "bulky waste", "risk_score": 6,
     "status": "Escalated", "duplicate_of": None, "resolved_at": None, "after_photo_path": None},
    {"id": 4, "created_at": _days_ago(1), "source": "whatsapp", "reporter_hash": "fakehash01", "landmark_id": 3,
     "photo_path": None, "ai_tag": "drain blockage", "final_tag": "drain blockage", "risk_score": 9,
     "status": "New", "duplicate_of": 1, "resolved_at": None, "after_photo_path": None},  # duplicate of case 1
    {"id": 5, "created_at": _days_ago(0), "source": "assisted", "reporter_hash": None, "landmark_id": 1,
     "photo_path": None, "ai_tag": None, "final_tag": None, "risk_score": None,
     "status": "New", "duplicate_of": None, "resolved_at": None, "after_photo_path": None},  # no tag/score yet
    {"id": 6, "created_at": _days_ago(4), "source": "whatsapp", "reporter_hash": "fakehash04", "landmark_id": 5,
     "photo_path": None, "ai_tag": "overflowing bin", "final_tag": "overflowing bin", "risk_score": 5,
     "status": "New", "duplicate_of": None, "resolved_at": None, "after_photo_path": None},
    {"id": 7, "created_at": _days_ago(10), "source": "whatsapp", "reporter_hash": "fakehash05", "landmark_id": 4,
     "photo_path": None, "ai_tag": "littering", "final_tag": "littering", "risk_score": 3,
     "status": "Resolved", "duplicate_of": None, "resolved_at": _days_ago(8), "after_photo_path": None},
    {"id": 8, "created_at": _days_ago(2), "source": "whatsapp", "reporter_hash": "fakehash05", "landmark_id": 4,
     "photo_path": None, "ai_tag": "littering", "final_tag": "littering", "risk_score": 4,
     "status": "Returned", "duplicate_of": None, "resolved_at": None, "after_photo_path": None},
]


def get_hotspot_landmark_ids():
    """
    TEMPORARY stand-in for the tech lead's hotspot function.
    This is NOT the real rule (3+ cases at one landmark within 7 days) -
    it just returns a hand-picked answer so the map can show a hotspot.
    Replace with a call to the tech lead's function when it exists.
    """
    return {3}
