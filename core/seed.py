"""
core/seed.py - landmarks and demo data.

Owner: tech lead (Stewart). The research lead (Kai Hong) owns the content of
seed/landmarks.csv: replace the placeholder places and GPS points with the list
confirmed with the JMB/MC (8-10 places), and say which ones the council (MBPJ) cleans
and which are next to a drain.

    python -m core.seed               create the database and load seed/landmarks.csv
    python -m core.seed --demo        ... and add demo cases (only if there are none yet)
    python -m core.seed --reset       delete ALL cases, photos and messages, then add demo cases

The app also loads landmarks.csv every time it starts, so editing the CSV and
restarting is enough. Landmarks removed from the CSV are hidden, not deleted,
because old cases still point at them.
"""

import argparse
import csv
import io
from datetime import timedelta

from PIL import Image

from core import cases, config, db


def sync_landmarks(path=None):
    path = path or config.LANDMARKS_CSV
    with open(path, newline="", encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    numbers = []
    with db.transaction() as conn:
        for row in rows:
            number = int(row["number"])
            owner = row.get("owner", "JMB/MC").strip()
            if owner not in ("JMB/MC", "MBPJ"):
                raise ValueError(f"landmarks.csv: owner must be JMB/MC or MBPJ, not '{owner}' (number {number})")
            values = (row["name"].strip(), float(row["lat"]), float(row["lng"]), owner,
                      int(str(row.get("near_drain", "0")).strip() in ("1", "yes", "true", "True")))
            existing = conn.execute("SELECT id FROM landmarks WHERE number = ?", (number,)).fetchone()
            if existing:
                conn.execute("UPDATE landmarks SET name = ?, lat = ?, lng = ?, owner = ?, near_drain = ?, active = 1 "
                             "WHERE number = ?", values + (number,))
            else:
                conn.execute("INSERT INTO landmarks (name, lat, lng, owner, near_drain, number) VALUES (?, ?, ?, ?, ?, ?)",
                             values + (number,))
            numbers.append(number)
        if numbers:
            marks = ",".join("?" * len(numbers))
            conn.execute(f"UPDATE landmarks SET active = 0 WHERE number NOT IN ({marks})", numbers)
    return len(numbers)


def reset_cases():
    """Delete every case, photo and message (landmarks stay)."""
    with db.transaction() as conn:
        for table in ("notifications", "case_events", "photos", "cases", "reporters"):
            conn.execute(f"DELETE FROM {table}")
        conn.execute("DELETE FROM sqlite_sequence WHERE name IN ('cases', 'photos', 'case_events', 'notifications')")
    for photo in config.PHOTO_DIR.glob("*"):
        if photo.is_file():
            photo.unlink()


# ---- Demo data ----------------------------------------------------------------
# Built from the team's own site-visit photos, pushed through the real rules, so the
# map shows a hotspot, a returned case, a merged duplicate, an assisted report and
# a case that needs its label checked. All marked source = "seed".

def _photo(name, variant=0):
    """A slightly different crop of a sample photo for each case, so the same-photo
    rule doesn't merge them (variant -1 = exactly the same bytes as variant 0)."""
    image = Image.open(config.SEED_PHOTO_DIR / name).convert("RGB")
    v = max(variant, 0)
    w, h = image.size
    box = (int(w * 0.04 * v), int(h * 0.03 * v), w - int(w * 0.02 * v), h - int(h * 0.04 * v))
    image = image.crop(box)
    image.thumbnail((1200, 1200))
    out = io.BytesIO()
    image.save(out, format="JPEG", quality=85)
    return out.getvalue()


def _tag(label, size, confidence=0.9, water=False, reason=""):
    return {"label": label, "confidence": confidence, "reason": reason or "Demo data", "size": size,
            "standing_water": water, "needs_review": confidence < 0.6, "model": "demo-seed"}


def _at(days=0, hours=0):
    return (config.now() - timedelta(days=days, hours=hours)).isoformat(timespec="seconds")


DEMO = [
    # (days ago, hours ago, landmark number, photo, variant, tag or None, description, later steps)
    (20, 0, 5, "dumping_field.jpg", 1, _tag("littering", "small", 0.84, reason="Scattered wrappers near the hall"),
     None, [("resolve", 19)]),
    (12, 0, 4, "bin_area_litter.jpg", 0, _tag("littering", "small", 0.8, reason="Scraps on the ground in front of bins"),
     None, [("resolve", 9)]),
    (9, 0, 2, "bags_roadside.jpg", 1, _tag("bulky_waste", "large", 0.86, reason="Several large bags and boards on the verge"),
     None, [("assign", 8.5, "Cleaning contractor"), ("resolve", 7)]),
    (5, 0, 3, "dumping_slope.jpg", 0, _tag("illegal_dumping", "large", 0.93, reason="Heap of plastic rubbish on a grass slope"),
     None, [("assign", 4, "Cleaning contractor")]),
    (3, 0, 4, "bags_roadside.jpg", 0, _tag("illegal_dumping", "medium", 0.88, reason="Pile of rubbish bags on the grass verge"),
     None, [("escalate", 2.5, "Council verge beside the main road; rubbish came back after cleanup")]),
    (2, 0, 3, "dumping_field.jpg", 0, _tag("illegal_dumping", "medium", 0.82, water=True,
                                           reason="Rubbish spread in the field; water in containers"), None, []),
    (2, -3, 3, "dumping_field.jpg", -1, _tag("illegal_dumping", "medium", 0.8), None, []),   # same photo again
    (1, 0, 3, None, 0, None, "Rubbish blocking the drain beside the playground; water not flowing",
     [("label", 0.9, "drain_blockage")]),
    (0, 6, 6, "bin_area_litter.jpg", 1, _tag("overflowing_bin", "medium", 0.55,
                                            reason="Bin area with rubbish around the bins"), None, []),
    (0, 0.5, 1, "bin_area_litter.jpg", 2, _tag("littering", "small", 0.77, reason="Small items scattered near the bins"),
     None, []),
]


def add_demo_cases():
    landmarks = {l["number"]: l for l in cases.get_landmarks()}
    timeline = []   # (when, step) so creating and closing happen in time order
    for days, hours, number, photo, variant, tag, description, steps in DEMO:
        if number not in landmarks:
            continue
        created = _at(days, hours)
        timeline.append((created, ("create", number, photo, variant, tag, description, steps, created)))
    timeline.sort(key=lambda item: item[0])

    later = []
    for created, (_, number, photo, variant, tag, description, steps, _) in timeline:
        # finish any earlier steps (e.g. a cleanup) that happened before this report
        later.sort(key=lambda item: item[0])
        while later and later[0][0] <= created:
            _do_step(*later.pop(0)[1])
        source = "assisted" if photo is None else "seed"
        case = cases.create_report(source=source, landmark_id=landmarks[number]["id"],
                                   photo_bytes=_photo(photo, variant) if photo else None,
                                   description=description, tag=tag, created_at=created, send_alerts=False)
        for step in steps:
            later.append((_at(step[1]), (case["id"],) + step))
    for _, step in sorted(later, key=lambda item: item[0]):
        _do_step(*step)
    return len(timeline)


def _do_step(case_id, action, days_ago, value=None):
    at = _at(days_ago)
    with db.transaction() as conn:
        if action == "resolve":
            conn.execute("UPDATE cases SET status = 'Resolved', resolved_at = ? WHERE id = ? OR duplicate_of = ?",
                         (at, case_id, case_id))
            conn.execute("INSERT INTO case_events (case_id, at, action, detail) VALUES (?, ?, 'resolved', ?)",
                         (case_id, at, "Resolved by JMB/MC (demo data, no after-photo)"))
        elif action == "assign":
            conn.execute("UPDATE cases SET status = 'Assigned', assigned_to = ? WHERE id = ? OR duplicate_of = ?",
                         (value, case_id, case_id))
            conn.execute("INSERT INTO case_events (case_id, at, action, detail) VALUES (?, ?, 'assigned', ?)",
                         (case_id, at, f"Assigned to {value}"))
        elif action == "escalate":
            conn.execute("UPDATE cases SET status = 'Escalated', escalation_note = ? WHERE id = ? OR duplicate_of = ?",
                         (value, case_id, case_id))
            conn.execute("INSERT INTO case_events (case_id, at, action, detail) VALUES (?, ?, 'escalated', ?)",
                         (case_id, at, f"Escalated to MBPJ (council): {value}"))
    if action == "label":
        cases.relabel(case_id, value)


def main():
    parser = argparse.ArgumentParser(description="Set up the WasteWise database.")
    parser.add_argument("--demo", action="store_true", help="add demo cases if there are none")
    parser.add_argument("--reset", action="store_true", help="delete ALL cases first, then add demo cases")
    args = parser.parse_args()

    db.init_db()
    print(f"Database: {config.DB_PATH}")
    print(f"Landmarks loaded from {config.LANDMARKS_CSV.name}: {sync_landmarks()}")

    if args.reset:
        answer = input("This deletes every case, photo and message. Type YES to continue: ")
        if answer.strip() != "YES":
            print("Nothing deleted.")
            return
        reset_cases()
        print("All cases deleted.")
    if args.demo or args.reset:
        existing = db.query_one("SELECT COUNT(*) AS n FROM cases")["n"]
        if existing:
            print(f"There are already {existing} cases, so no demo data was added (use --reset to start again).")
            return
        print(f"Demo cases added: {add_demo_cases()}")


if __name__ == "__main__":
    main()
