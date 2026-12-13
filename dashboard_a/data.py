# where our dashboard gets its cases from.
# it used to read the bot's report files or the fake data in sample_data.py.
# now it reads the tech lead's sqlite database (core/cases.py), like the comment said:
# "once the tech lead's database is ready, only this file needs to change"

from core import cases


def get_landmarks():
    return cases.get_landmarks()


def get_hotspot_landmark_ids():
    # the real rule from core/rules.py: 3+ cases at one landmark in the last 7 days
    return set(cases.current_hotspots())


def get_hotspot_counts():
    return cases.current_hotspots()


def get_cases():
    # every case, duplicates included (routes.py leaves duplicates out of the counts).
    # "id" is the case number people see (WW-0007), so the popup links open the case page.
    return [to_map_case(c) for c in cases.all_cases()]


def to_map_case(case):
    return {
        "id": case["ref"],
        "created_at": case["created_at"],
        "source": case["source"],
        "landmark_id": case["landmark_id"],
        "ai_tag": case["ai_tag"],
        "ai_confidence": case["ai_confidence"],
        "needs_review": bool(case["needs_review"]),
        "size": case["size"],
        "standing_water": case["standing_water"],
        "final_tag": case["final_tag"],
        "risk_score": case["risk_score"],
        "risk_level": case["risk_level"],
        "status": case["status"],
        "duplicate_of": case["duplicate_of"],
        "resolved_at": case["resolved_at"],
    }
