# where our dashboard gets its cases from.
# "bot" reads the report files the whatsapp bot saves (same as dashboard b does),
# "sample" uses the fake data in sample_data.py
# once the tech lead's database is ready, only this file needs to change

import json
import os

from dashboard_a import sample_data

DATA_SOURCE = "bot"

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BOT_REPORT_DIR = os.path.join(ROOT_DIR, "bot_whatsapp", "reports")


def get_landmarks():
    return sample_data.LANDMARKS


def get_hotspot_landmark_ids():
    # the real hotspot rule is the tech lead's job, so with real reports we show none for now
    if DATA_SOURCE == "sample":
        return sample_data.get_hotspot_landmark_ids()
    return set()


def get_cases():
    if DATA_SOURCE == "sample":
        return sample_data.CASES
    return [report_to_case(r) for r in load_bot_reports()]


def load_bot_reports():
    if not os.path.isdir(BOT_REPORT_DIR):
        return []
    reports = []
    for name in sorted(os.listdir(BOT_REPORT_DIR)):
        if name.endswith(".json"):
            with open(os.path.join(BOT_REPORT_DIR, name), encoding="utf-8") as f:
                reports.append(json.load(f))
    return reports


def landmark_id_for(location_name):
    for landmark in get_landmarks():
        if landmark["name"] == location_name:
            return landmark["id"]
    return None


def report_to_case(report):
    # the ai fields show up a few seconds after the report is saved, so they may be missing.
    # waste_type is what dashboard b shows (and lets the jmb fix), e.g. "Illegal dumping"
    tag = report.get("waste_type")
    if tag:
        tag = tag.lower().replace(" ", "_")
    return {
        "id": report.get("report_id"),
        "created_at": report.get("date"),
        "source": report.get("source", "whatsapp"),
        "reporter_hash": None,
        "landmark_id": landmark_id_for(report.get("location")),
        "photo_path": report.get("photo"),
        "ai_tag": report.get("ai_tag"),
        "ai_confidence": report.get("ai_confidence"),
        "needs_review": report.get("needs_review", False),
        "size": report.get("size"),
        "standing_water": report.get("standing_water"),
        "final_tag": tag,
        "risk_score": report.get("risk_score"),
        "risk_level": report.get("risk_level"),
        "status": report.get("status", "New"),
        "duplicate_of": None,
        "resolved_at": report.get("closed_at"),
        "after_photo_path": report.get("after_photo"),
    }
