"""
test_rules.py - checks the risk score and recurrence rule. No API key needed.

Run:  py test_rules.py
Every line should say PASS. Run it again after changing any points or rules.
"""

from datetime import datetime

from recurrence import check_returned, recent_report_count, times_returned
from risk import max_possible_score, risk_score

passed = failed = 0


def check(name, condition):
    global passed, failed
    if condition:
        passed += 1
        print(f"PASS  {name}")
    else:
        failed += 1
        print(f"FAIL  {name}")


NOW = datetime(2026, 11, 25, 10, 0)

PAST = [
    {"id": 1, "landmark_id": "playground", "status": "Resolved",
     "reported_at": "2026-11-10T09:00:00", "resolved_at": "2026-11-15T17:00:00"},
    {"id": 2, "landmark_id": "playground", "status": "Resolved",
     "reported_at": "2026-10-01T09:00:00", "resolved_at": "2026-10-02T09:00:00"},
    {"id": 3, "landmark_id": "block_c_drain", "status": "Assigned",
     "reported_at": "2026-11-20T09:00:00", "resolved_at": None},
    {"id": 4, "landmark_id": "car_park", "status": "Resolved",
     "reported_at": "2026-10-20T09:00:00", "resolved_at": "2026-10-25T09:00:00"},
    {"id": 5, "landmark_id": "playground", "status": "Resolved", "returned": True,
     "reported_at": "2026-11-18T09:00:00", "resolved_at": "2026-11-19T09:00:00"},
]

# ---- Recurrence ----
r = check_returned("playground", NOW, PAST)
check("Playground: resolved 6 days ago -> returned", r["returned"] and r["days_since_resolved"] == 6)
check("Playground: points to the most recent resolved case", r["previous_case_id"] == 5)
check("Car park: resolved 31 days ago -> not returned", not check_returned("car_park", NOW, PAST)["returned"])
check("Block C drain: open case, never resolved -> not returned",
      not check_returned("block_c_drain", NOW, PAST)["returned"])
check("Unknown landmark -> not returned", not check_returned("lobby", NOW, PAST)["returned"])
check("Exactly 14 days after cleanup still counts",
      check_returned("car_park", datetime(2026, 11, 8, 9, 0), PAST)["returned"])
check("Recent reports at playground in 30 days = 2", recent_report_count("playground", NOW, PAST) == 2)
check("Playground came back once before", times_returned("playground", PAST) == 1)

# ---- Risk score ----
drain = risk_score({"label": "drain_blockage", "size": "large", "standing_water": True},
                   near_drain=True, recent_reports=3, returned=True)
check("Worst drain case scores High", drain["level"] == "High")
check("Drain blockage doesn't get the near-drain points twice",
      not any("Next to a drain" in x for x in drain["reasons"]))

litter = risk_score({"label": "littering", "size": "small", "standing_water": False})
check("Small litter scores Low", litter["level"] == "Low" and litter["score"] == 10)

dump_far = risk_score({"label": "illegal_dumping", "size": "large", "standing_water": False})
dump_near = risk_score({"label": "illegal_dumping", "size": "large", "standing_water": False}, near_drain=True)
check("Same dumping scores higher next to a drain", dump_near["score"] > dump_far["score"])

water = risk_score({"label": "overflowing_bin", "size": "medium", "standing_water": True})
dry = risk_score({"label": "overflowing_bin", "size": "medium", "standing_water": False})
check("Standing water raises the score", water["score"] > dry["score"])

check("Not rubbish scores 0", risk_score({"label": "not_rubbish"})["score"] == 0)
check("Tagging error can't be scored yet", risk_score({"label": "error"})["score"] is None)
check("Works with an old tag that has no size", risk_score({"label": "bulky_waste"})["score"] == 25)
check("Scale tops out at 100", max_possible_score() == 100)

print(f"\n{passed} passed, {failed} failed")
if failed:
    raise SystemExit(1)
