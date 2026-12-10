# all of dashboard a's pages and apis live here.
# the tech lead can plug them into the main app with:
#     from dashboard_a.routes import router as dashboard_a_router
#     app.include_router(dashboard_a_router)

import json
import os
import threading
import uuid
from datetime import datetime, timedelta
from html import escape

from fastapi import APIRouter, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, Response

from dashboard_a import data

router = APIRouter()

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
STATIC_DIR = os.path.join(BASE_DIR, "static")
UPLOAD_DIR = os.path.join(BASE_DIR, "uploads")
os.makedirs(UPLOAD_DIR, exist_ok=True)

ALLOWED_TYPES = {
    "image/jpeg": ".jpg",
    "image/png": ".png",
    "image/webp": ".webp",
}

OPEN_STATUSES = {"New", "Assigned", "Escalated", "Returned"}


def safe_file(folder, file_path):
    # stops sneaky paths like "../../secret.txt" from reading files outside the folder
    full_path = os.path.realpath(os.path.join(folder, file_path))
    if not full_path.startswith(os.path.realpath(folder) + os.sep) or not os.path.isfile(full_path):
        raise HTTPException(status_code=404)
    return full_path


@router.get("/dashboard-a/static/{file_path:path}")
def static_file(file_path: str):
    return FileResponse(safe_file(STATIC_DIR, file_path))


# ---- fake whatsapp page ----

@router.get("/dev/fake-whatsapp")
def fake_whatsapp_page():
    return FileResponse(os.path.join(STATIC_DIR, "fake_whatsapp.html"))


@router.post("/dev/fake-upload")
async def fake_upload(request: Request, photo: UploadFile = File(...)):
    # twilio hands the bot a link to the photo, so in twilio mode we save it here and pass the link on
    extension = ALLOWED_TYPES.get(photo.content_type)
    if extension is None:
        return Response("Only JPG, PNG or WEBP photos are allowed.", status_code=400)

    filename = uuid.uuid4().hex + extension
    with open(os.path.join(UPLOAD_DIR, filename), "wb") as f:
        f.write(await photo.read())

    url = f"{request.base_url}dev/uploads/{filename}"
    return {"url": url, "content_type": photo.content_type}


@router.get("/dev/uploads/{filename}")
def uploaded_photo(filename: str):
    return FileResponse(safe_file(UPLOAD_DIR, filename))


# stand-in bot for twilio mode. bin it once the real bot speaks twilio
@router.post("/dev/temp-echo-webhook")
def temp_echo_webhook(
    From: str = Form(...),
    Body: str = Form(""),
    NumMedia: int = Form(0),
    MediaUrl0: str = Form(None),
    MediaContentType0: str = Form(None),
):
    if NumMedia > 0:
        reply = f"[TEMP ECHO] Got photo ({MediaContentType0}). Reply a landmark number."
    elif Body.strip():
        reply = f'[TEMP ECHO] You said: "{Body}" (from {From})'
    else:
        reply = "[TEMP ECHO] Empty message."

    twiml = f"<?xml version='1.0' encoding='UTF-8'?><Response><Message>{escape(reply)}</Message></Response>"
    return Response(content=twiml, media_type="application/xml")


# ---- live map ----

@router.get("/dashboard/map")
def map_page():
    return FileResponse(os.path.join(STATIC_DIR, "map.html"))


def case_tag(case):
    tag = case["final_tag"] or case["ai_tag"]
    if tag == "error":
        return None
    return tag


def landmark_summary(landmark, all_cases, hotspot_ids):
    all_reports = [c for c in all_cases if c["landmark_id"] == landmark["id"]]
    cases = [c for c in all_reports if c["duplicate_of"] is None]
    open_cases = [c for c in cases if c["status"] in OPEN_STATUSES]

    status_counts = {}
    for status in ["New", "Assigned", "Escalated", "Returned"]:
        status_counts[status] = len([c for c in open_cases if c["status"] == status])

    highest_risk = None
    highest_risk_level = None
    highest_risk_tag = None
    for case in open_cases:
        if case["risk_score"] is not None:
            if highest_risk is None or case["risk_score"] > highest_risk:
                highest_risk = case["risk_score"]
                highest_risk_level = case["risk_level"]
                highest_risk_tag = case_tag(case)

    tag_counts = {}
    for case in open_cases:
        tag = case_tag(case)
        if tag:
            tag_counts[tag] = tag_counts.get(tag, 0) + 1
    most_reported = max(tag_counts, key=tag_counts.get) if tag_counts else None

    last_report = None
    for case in all_reports:
        if case["created_at"] and (last_report is None or case["created_at"] > last_report):
            last_report = case["created_at"]

    thirty_days_ago = (datetime.now() - timedelta(days=30)).isoformat(timespec="minutes")
    fixed_last_30_days = len([
        c for c in cases
        if c["status"] == "Resolved" and c["resolved_at"] and c["resolved_at"] >= thirty_days_ago
    ])

    return {
        "id": landmark["id"],
        "number": landmark["number"],
        "name": landmark["name"],
        "lat": landmark["lat"],
        "lng": landmark["lng"],
        "owner": landmark["owner"],
        "open_cases": len(open_cases),
        "hotspot": landmark["id"] in hotspot_ids,
        "status_counts": status_counts,
        "highest_risk": highest_risk,
        "highest_risk_level": highest_risk_level,
        "highest_risk_tag": highest_risk_tag,
        "most_reported": most_reported,
        "last_report": last_report,
        "fixed_last_30_days": fixed_last_30_days,
        "open_case_list": newest_open_cases(open_cases),
    }


def newest_open_cases(open_cases, how_many=5):
    # just the newest few, so the popup doesn't get huge
    newest = sorted(open_cases, key=lambda c: c["created_at"] or "", reverse=True)[:how_many]
    return [{"id": c["id"], "status": c["status"], "created_at": c["created_at"]} for c in newest]


@router.get("/dashboard/api/map-data")
def map_data():
    all_cases = data.get_cases()
    hotspot_ids = data.get_hotspot_landmark_ids()
    return [landmark_summary(landmark, all_cases, hotspot_ids) for landmark in data.get_landmarks()]


# ---- assisted report form ----
# for a jmb/mc member or block rep reporting on behalf of a resident without a smartphone.
# saves the report the same way the bot does, so the map and dashboard b pick it up

BOT_DIR = os.path.join(os.path.dirname(BASE_DIR), "bot_whatsapp")
BOT_REPORT_DIR = os.path.join(BOT_DIR, "reports")
BOT_PHOTO_DIR = os.path.join(BOT_DIR, "photos")
NO_PHOTO_FILE = "assisted_no_photo.svg"

# dashboard b always shows a photo, so reports without one get this little picture instead
NO_PHOTO_SVG = """<svg xmlns="http://www.w3.org/2000/svg" width="800" height="400">
<rect width="800" height="400" fill="#e8eaed"/>
<text x="400" y="190" font-family="Arial" font-size="34" fill="#5f6368" text-anchor="middle">No photo</text>
<text x="400" y="240" font-family="Arial" font-size="22" fill="#80868b" text-anchor="middle">reported for a resident</text>
</svg>"""


@router.get("/dashboard/assisted-report")
def assisted_report_page():
    return FileResponse(os.path.join(STATIC_DIR, "assisted_report.html"))


@router.post("/dashboard/api/assisted-report")
async def assisted_report(
    landmark_id: int = Form(0),
    description: str = Form(""),
    photo: UploadFile | None = File(None),
):
    landmark = next((l for l in data.get_landmarks() if l["id"] == landmark_id), None)
    if landmark is None:
        raise HTTPException(status_code=400, detail="Please select a location.")

    description = description.strip()
    if not description:
        raise HTTPException(status_code=400, detail="Please enter a description.")
    if len(description) > 500:
        raise HTTPException(status_code=400, detail="Description must be under 500 characters.")

    os.makedirs(BOT_REPORT_DIR, exist_ok=True)
    os.makedirs(BOT_PHOTO_DIR, exist_ok=True)

    report_id = "WW-" + uuid.uuid4().hex[:12].upper()
    photo_data = None

    if photo is not None and photo.filename:
        extension = ALLOWED_TYPES.get(photo.content_type)
        if extension is None:
            raise HTTPException(status_code=400, detail="Only JPG, PNG or WEBP photos are allowed.")
        photo_data = await photo.read()
        if len(photo_data) > 5 * 1024 * 1024:
            raise HTTPException(status_code=400, detail="Photo too large. Maximum size is 5 MB.")
        photo_name = report_id + extension
        with open(os.path.join(BOT_PHOTO_DIR, photo_name), "wb") as f:
            f.write(photo_data)
    else:
        photo_name = NO_PHOTO_FILE
        no_photo_path = os.path.join(BOT_PHOTO_DIR, NO_PHOTO_FILE)
        if not os.path.isfile(no_photo_path):
            with open(no_photo_path, "w", encoding="utf-8") as f:
                f.write(NO_PHOTO_SVG)

    report = {
        "report_id": report_id,
        "location": landmark["name"],
        "photo": photo_name,
        "status": "New",
        "date": datetime.now().astimezone().isoformat(),
        "source": "assisted",
        "description": description,
    }
    report_path = os.path.join(BOT_REPORT_DIR, report_id + ".json")
    with open(report_path, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=4)

    # same gemini step the bot uses, so assisted reports get tagged too
    if photo_data:
        from pathlib import Path
        from bot_whatsapp.main import tag_report
        threading.Thread(target=tag_report, args=(Path(report_path), photo_data), daemon=True).start()

    return {"report_id": report_id, "location": landmark["name"], "has_photo": photo_data is not None}
