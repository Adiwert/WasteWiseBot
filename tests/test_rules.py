"""The tech lead's duplicate and hotspot rules (core/rules.py), with plain dicts."""

from datetime import datetime, timedelta

from core import rules

NOW = datetime(2026, 12, 10, 12, 0)


def case(id, landmark=3, hours_ago=1, tag="illegal_dumping", status="New", duplicate_of=None, final_tag=None):
    return {"id": id, "landmark_id": landmark, "created_at": (NOW - timedelta(hours=hours_ago)).isoformat(),
            "ai_tag": tag, "final_tag": final_tag, "status": status, "duplicate_of": duplicate_of}


def new(id=10, landmark=3, tag="illegal_dumping"):
    return {"id": id, "landmark_id": landmark, "created_at": NOW.isoformat(), "ai_tag": tag, "final_tag": None}


# ---- Duplicate rule 1: same photo ----

def test_same_photo_is_a_duplicate_even_at_another_place():
    past = [case(1, landmark=5, hours_ago=30)]
    result = rules.find_duplicate(new(landmark=3), past, ["abc"], {"abc": 1})
    assert result["duplicate_of"] == 1 and "photo" in result["reason"]


def test_same_photo_older_than_7_days_is_not_a_duplicate():
    past = [case(1, hours_ago=24 * 8)]
    assert rules.find_duplicate(new(), past, ["abc"], {"abc": 1}) is None


def test_same_photo_points_at_the_first_case_not_a_duplicate():
    past = [case(1, hours_ago=5), case(2, hours_ago=4, duplicate_of=1)]
    assert rules.find_duplicate(new(), past, ["abc"], {"abc": 2})["duplicate_of"] == 1


# ---- Duplicate rule 2: same place, same problem, open, 48 hours ----

def test_same_place_same_type_within_48_hours_is_a_duplicate():
    assert rules.find_duplicate(new(), [case(1, hours_ago=47)])["duplicate_of"] == 1


def test_older_than_48_hours_is_a_new_case():
    assert rules.find_duplicate(new(), [case(1, hours_ago=49)]) is None


def test_different_waste_type_is_a_new_case():
    assert rules.find_duplicate(new(tag="drain_blockage"), [case(1)]) is None


def test_different_place_is_a_new_case():
    assert rules.find_duplicate(new(landmark=4), [case(1, landmark=3)]) is None


def test_resolved_case_is_not_merged_into():
    assert rules.find_duplicate(new(), [case(1, status="Resolved")]) is None


def test_untagged_report_is_kept_separate():
    assert rules.find_duplicate(new(tag=None), [case(1)]) is None
    assert rules.find_duplicate(new(), [case(1, tag="error")]) is None


def test_jmb_label_correction_counts():
    assert rules.find_duplicate(new(tag="bulky_waste"), [case(1, tag="littering", final_tag="bulky_waste")]) is not None


def test_not_rubbish_is_never_a_duplicate():
    assert rules.find_duplicate(new(tag="not_rubbish"), [case(1, tag="not_rubbish")]) is None


def test_picks_the_first_matching_case():
    past = [case(1, hours_ago=30), case(2, hours_ago=10)]
    assert rules.find_duplicate(new(), past)["duplicate_of"] == 1


def test_only_earlier_reports_count():
    assert rules.find_duplicate(new(id=5), [case(6, hours_ago=0)]) is None


# ---- Hotspot rule: 3+ cases at one landmark in 7 days ----

def test_three_cases_in_7_days_make_a_hotspot():
    cases = [case(1, hours_ago=24 * 6), case(2, hours_ago=24 * 2, tag="littering"), case(3, hours_ago=1, tag="drain_blockage")]
    assert rules.hotspots(cases, NOW) == {3: 3}


def test_two_cases_are_not_a_hotspot():
    assert rules.hotspots([case(1), case(2, tag="littering")], NOW) == {}


def test_old_cases_duplicates_and_not_rubbish_do_not_count():
    cases = [case(1, hours_ago=24 * 8), case(2), case(3, duplicate_of=2), case(4, tag="not_rubbish")]
    assert rules.hotspot_counts(cases, NOW) == {3: 1}


def test_resolved_cases_still_count_for_hotspots():
    cases = [case(1, status="Resolved"), case(2, status="Resolved", tag="littering"), case(3, tag="bulky_waste")]
    assert rules.hotspots(cases, NOW) == {3: 3}


def test_became_hotspot_only_fires_on_the_third_case():
    cases = [case(1, hours_ago=3), case(2, hours_ago=2, tag="littering")]
    third = case(3, hours_ago=0, tag="bulky_waste")
    fourth = case(4, hours_ago=0, tag="drain_blockage")
    assert not rules.became_hotspot(cases[1], cases)
    assert rules.became_hotspot(third, cases + [third])
    assert not rules.became_hotspot(fourth, cases + [third, fourth])
