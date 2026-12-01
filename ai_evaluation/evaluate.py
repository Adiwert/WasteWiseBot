"""
evaluate.py - measures how accurate the Gemini tagging is.

It reads labels.csv (the correct label for each photo, chosen by a person),
tags every photo with Gemini, and compares the two.

Run it from this folder:
    python evaluate.py
    python evaluate.py --photos "..\\photos"
    python evaluate.py --fake          (no API calls; just checks the script works)

Outputs:
    results.csv  - one row per photo: correct label, Gemini's label, confidence, reason
    report.md    - accuracy summary to use in the report and slides

Already-tagged photos are kept in results.csv and skipped on the next run, so if
you hit the free-tier daily limit you can simply run it again tomorrow.
Use --fresh to tag everything again (for example after changing the prompt).
"""

import argparse
import csv
import random
import time
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).parent
IMAGE_TYPES = {".jpg", ".jpeg", ".png", ".heic", ".heif", ".webp"}

# Same list and order as tagger.LABELS (copied so --fake works without the SDK).
LABELS = ["illegal_dumping", "bulky_waste", "overflowing_bin",
          "littering", "drain_blockage", "not_rubbish"]

RESULT_FIELDS = ["filename", "true_label", "also_acceptable", "predicted",
                 "confidence", "size", "standing_water", "needs_review", "reason", "seconds", "model"]


def find_photos(folder: Path) -> dict:
    """Map every photo filename under the folder (and subfolders) to its path."""
    found = {}
    for p in folder.rglob("*"):
        if p.suffix.lower() in IMAGE_TYPES:
            if p.name in found:
                print(f"  Warning: two photos named {p.name}; using {found[p.name]}")
                continue
            found[p.name] = p
    return found


def read_labels(path: Path) -> list:
    """Read labels.csv and check every label is a valid one."""
    rows, problems = [], []
    with open(path, newline="", encoding="utf-8-sig") as f:
        for n, row in enumerate(csv.DictReader(f), start=2):
            name = (row.get("filename") or "").strip()
            true = (row.get("true_label") or "").strip()
            also = [a.strip() for a in (row.get("also_acceptable") or "").split(";") if a.strip()]
            if not name or not true:
                continue  # unlabelled rows are skipped
            for label in [true] + also:
                if label not in LABELS:
                    problems.append(f"  line {n}: '{label}' is not a valid label")
            rows.append({"filename": name, "true_label": true, "also_acceptable": also})
    if problems:
        raise SystemExit("labels.csv has problems:\n" + "\n".join(problems)
                         + "\nValid labels: " + ", ".join(LABELS))
    return rows


def load_previous(path: Path) -> dict:
    if not path.exists():
        return {}
    with open(path, newline="", encoding="utf-8") as f:
        return {r["filename"]: r for r in csv.DictReader(f) if r.get("predicted") not in (None, "", "error")}


def fake_tag(_path) -> dict:
    """Stand-in for Gemini, used with --fake to test the script."""
    label = random.choice(LABELS)
    conf = round(random.uniform(0.4, 0.99), 2)
    return {"label": label, "confidence": conf, "reason": "fake result",
            "size": random.choice(["small", "medium", "large"]), "standing_water": random.random() < 0.2,
            "needs_review": conf < 0.6, "model": "fake"}


def tag_all(rows, photos, previous, tag, delay):
    results = []
    todo = [r for r in rows if r["filename"] not in previous]
    print(f"{len(rows)} labelled photos, {len(rows) - len(todo)} already tagged, {len(todo)} to tag.")
    for i, row in enumerate(rows):
        name = row["filename"]
        base = {"filename": name, "true_label": row["true_label"],
                "also_acceptable": ";".join(row["also_acceptable"])}
        if name in previous:
            old = previous[name]
            results.append({**old, **base})
            continue
        if name not in photos:
            print(f"  Missing photo: {name} (skipped)")
            continue
        start = time.time()
        out = tag(photos[name])
        secs = round(time.time() - start, 1)
        results.append({**base, "predicted": out["label"], "confidence": out["confidence"],
                        "size": out.get("size", ""), "standing_water": out.get("standing_water", ""),
                        "needs_review": out["needs_review"], "reason": out["reason"],
                        "seconds": secs, "model": out["model"]})
        mark = "OK " if out["label"] == row["true_label"] else "-- "
        print(f"  {mark}{name}: {out['label']} ({out['confidence']}) expected {row['true_label']}")
        if delay and i < len(rows) - 1:
            time.sleep(delay)  # stay under the free tier's requests-per-minute limit
    return results


def save_results(results, path: Path):
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=RESULT_FIELDS, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(results)


def pct(a, b):
    return f"{100 * a / b:.0f}%" if b else "n/a"


def build_report(results) -> str:
    errors = [r for r in results if r["predicted"] == "error"]
    scored = [r for r in results if r["predicted"] != "error"]
    n = len(scored)
    strict = sum(r["predicted"] == r["true_label"] for r in scored)
    lenient = sum(r["predicted"] == r["true_label"]
                  or r["predicted"] in r["also_acceptable"].split(";") for r in scored)

    # Can it tell rubbish from not-rubbish? This is what the bot relies on.
    is_rubbish = lambda label: label != "not_rubbish"
    rubbish_right = sum(is_rubbish(r["predicted"]) == is_rubbish(r["true_label"]) for r in scored)
    false_alarms = sum(r["true_label"] == "not_rubbish" and r["predicted"] != "not_rubbish" for r in scored)
    missed = sum(r["true_label"] != "not_rubbish" and r["predicted"] == "not_rubbish" for r in scored)

    confusion = defaultdict(Counter)
    for r in scored:
        confusion[r["true_label"]][r["predicted"]] += 1

    times = [float(r["seconds"]) for r in scored if r.get("seconds")]
    flagged = sum(str(r.get("needs_review")) == "True" for r in scored)
    models = sorted({r.get("model", "") for r in scored})

    lines = [
        "# Gemini tagging accuracy",
        "",
        f"Run on {datetime.now():%d %b %Y %H:%M}, model: {', '.join(models)}.",
        f"Photos tagged: {n}" + (f" ({len(errors)} more failed and are not counted)" if errors else ""),
    ]
    if errors:
        lines.append(f"First error: {errors[0]['reason']}")
    lines += [
        "",
        "## Headline",
        "",
        f"- **Exact label correct:** {strict}/{n} = {pct(strict, n)} (target: at least 80%)",
        f"- **Correct, counting acceptable second labels:** {lenient}/{n} = {pct(lenient, n)}",
        f"- **Rubbish vs not rubbish correct:** {rubbish_right}/{n} = {pct(rubbish_right, n)}",
        f"- **False alarms** (no rubbish, but tagged as rubbish): {false_alarms}",
        f"- **Missed reports** (rubbish, but tagged not_rubbish): {missed}",
        f"- **Flagged for JMB/MC review** (confidence below 0.6): {flagged}",
    ]
    if times:
        lines.append(f"- **Average time per photo:** {sum(times) / len(times):.1f} s")

    lines += ["", "## By label", "",
              "| Label | Photos | Correct | Accuracy |", "| --- | --- | --- | --- |"]
    for label in LABELS:
        total = sum(confusion[label].values())
        right = confusion[label][label]
        lines.append(f"| {label} | {total} | {right} | {pct(right, total)} |")

    lines += ["", "## Confusion table", "",
              "Rows are the correct label, columns are Gemini's label.", "",
              "| correct \\ Gemini | " + " | ".join(LABELS) + " |",
              "| --- |" + " --- |" * len(LABELS)]
    for label in LABELS:
        lines.append(f"| {label} | " + " | ".join(str(confusion[label][p]) for p in LABELS) + " |")

    wrong = [r for r in scored if r["predicted"] != r["true_label"]]
    if wrong:
        lines += ["", "## Mistakes", "", "| Photo | Correct | Gemini | Confidence | Gemini's reason |",
                  "| --- | --- | --- | --- | --- |"]
        for r in wrong:
            lines.append(f"| {r['filename']} | {r['true_label']} | {r['predicted']} | "
                         f"{r['confidence']} | {r['reason'].replace('|', '/')} |")

    small = [label for label in LABELS if sum(confusion[label].values()) < 10]
    if small:
        lines += ["", f"Note: fewer than 10 test photos for {', '.join(small)}, "
                      "so accuracy for those labels is not reliable yet."]
    return "\n".join(lines) + "\n"


def main():
    parser = argparse.ArgumentParser(description="Measure Gemini tagging accuracy.")
    parser.add_argument("--photos", default=str(HERE.parent / "photos"),
                        help="folder with the test photos (subfolders are searched too)")
    parser.add_argument("--labels", default=str(HERE / "labels.csv"))
    parser.add_argument("--delay", type=float, default=7,
                        help="seconds to wait between photos (free tier limit)")
    parser.add_argument("--fresh", action="store_true", help="ignore old results and tag everything again")
    parser.add_argument("--fake", action="store_true", help="test the script without calling Gemini")
    args = parser.parse_args()

    results_path, report_path = HERE / "results.csv", HERE / "report.md"
    photos = find_photos(Path(args.photos))
    print(f"Found {len(photos)} photos in {args.photos}")
    rows = read_labels(Path(args.labels))

    if args.fake:
        tag, delay = fake_tag, 0
        results_path, report_path = HERE / "results_fake.csv", HERE / "report_fake.md"
    else:
        from tagger import tag_photo
        tag, delay = tag_photo, args.delay

    previous = {} if args.fresh or args.fake else load_previous(results_path)
    results = tag_all(rows, photos, previous, tag, delay)
    save_results(results, results_path)
    report = build_report(results)
    report_path.write_text(report, encoding="utf-8")
    print("\n" + report)
    print(f"Saved {results_path.name} and {report_path.name}")


if __name__ == "__main__":
    main()
