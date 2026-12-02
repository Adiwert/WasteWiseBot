"""
Dashboard A routes.

All routes are on one APIRouter, so the tech lead can add them to the main app
with ONE line:
    from dashboard_a.routes import router as dashboard_a_router
    app.include_router(dashboard_a_router)

Until the main app exists, run dev_server.py to test (see the comment in that file).

URLs (all under /dev/, /dashboard/ or /dashboard-a/ so they don't clash with anyone):
    /dev/fake-whatsapp           Task 1 - fake WhatsApp page
    /dev/fake-upload             Task 1 - saves a photo, returns a local URL
    /dev/uploads/<file>          Task 1 - serves those saved photos
    /dev/temp-echo-webhook       Task 1 - TEMPORARY placeholder bot
    /dashboard/map               Task 2 - live map page
    /dashboard/api/map-data      Task 2 - pin data for the map (JSON)
    /dashboard-a/static/<file>   our HTML, CSS, JS and Leaflet files
"""

import os
import uuid
from datetime import datetime, timedelta
from html import escape

from fastapi import APIRouter, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, Response

from dashboard_a import sample_data  # TEMPORARY - swap for the real database later

router = APIRouter()

# Folder paths are worked out from this file's location,
# so it works no matter which folder you start the server from.
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
STATIC_DIR = os.path.join(BASE_DIR, "static")
UPLOAD_DIR = os.path.join(BASE_DIR, "uploads")  # gitignored - never commit photos
os.makedirs(UPLOAD_DIR, exist_ok=True)

# Only these photo types are accepted, mapped to the file extension we save with.
ALLOWED_TYPES = {
    "image/jpeg": ".jpg",
    "image/png": ".png",
    "image/webp": ".webp",
}

# Statuses that count as "still open" on the map.
OPEN_STATUSES = {"New", "Assigned", "Escalated", "Returned"}


def safe_file(folder, file_path):
    """
    Returns the full path of a file inside `folder`, or a 404 error.
    The check stops tricks like "../../secret.txt" reading files outside the folder.
    """
    full_path = os.path.realpath(os.path.join(folder, file_path))
    if not full_path.startswith(os.path.realpath(folder) + os.sep) or not os.path.isfile(full_path):
        raise HTTPException(status_code=404)
    return full_path


@router.get("/dashboard-a/static/{file_path:path}")
def static_file(file_path: str):
    return FileResponse(safe_file(STATIC_DIR, file_path))


# ===========================================================================
# Task 1 - Fake WhatsApp page
# ===========================================================================

@router.get("/dev/fake-whatsapp")
def fake_whatsapp_page():
    return FileResponse(os.path.join(STATIC_DIR, "fake_whatsapp.html"))


@router.post("/dev/fake-upload")
async def fake_upload(request: Request, photo: UploadFile = File(...)):
    """
    Saves a photo from the fake WhatsApp page and returns a local URL.
    Twilio gives the bot a URL for each photo, so we copy that behaviour:
    the page uploads here first, then sends the URL to the bot as MediaUrl0.
    """
    extension = ALLOWED_TYPES.get(photo.content_type)
    if extension is None:
        return Response("Only JPG, PNG or WEBP photos are allowed.", status_code=400)

    # Random file name, so two uploads never overwrite each other
    # and the original file name (which might be personal) is not kept.
    filename = uuid.uuid4().hex + extension
    with open(os.path.join(UPLOAD_DIR, filename), "wb") as f:
        f.write(await photo.read())

    # request.base_url is e.g. "http://localhost:8001/"
    url = f"{request.base_url}dev/uploads/{filename}"
    return {"url": url, "content_type": photo.content_type}


@router.get("/dev/uploads/{filename}")
def uploaded_photo(filename: str):
    return FileResponse(safe_file(UPLOAD_DIR, filename))


# TEMPORARY - placeholder bot. DELETE when the real bot webhook exists.
@router.post("/dev/temp-echo-webhook")
def temp_echo_webhook(
    From: str = Form(...),
    Body: str = Form(""),
    NumMedia: int = Form(0),
    MediaUrl0: str = Form(None),
    MediaContentType0: str = Form(None),
):
    if NumMedia > 0:
        reply = f"[TEMP ECHO] Got  photo ({MediaContentType0}). Reply a landmark number."
    elif Body.strip():
        reply = f'[TEMP ECHO] You said: "{Body}" (from {From})'
    else:
        reply = "[TEMP ECHO] Empty message."

    # TwiML = the small XML format Twilio expects back from a webhook.
    # escape() stops characters like < or & from breaking the XML.
    twiml = f"<?xml version='1.0' encoding='UTF-8'?><Response><Message>{escape(reply)}</Message></Response>"
    return Response(content=twiml, media_type="application/xml")


# ===========================================================================
# Task 2 - Live map
# ===========================================================================

@router.get("/dashboard/map")
def map_page():
    return FileResponse(os.path.join(STATIC_DIR, "map.html"))


def case_tag(case):
    return case["final_tag"] or case["ai_tag"]


def landmark_summary(landmark, hotspot_ids):
    all_reports = [c for c in sample_data.CASES if c["landmark_id"] == landmark["id"]]
    cases = [c for c in all_reports if c["duplicate_of"] is None]
    open_cases = [c for c in cases if c["status"] in OPEN_STATUSES]

    status_counts = {}
    for status in ["New", "Assigned", "Escalated", "Returned"]:
        status_counts[status] = len([c for c in open_cases if c["status"] == status])

    highest_risk = None
    highest_risk_tag = None
    for case in open_cases:
        if case["risk_score"] is not None:
            if highest_risk is None or case["risk_score"] > highest_risk:
                highest_risk = case["risk_score"]
                highest_risk_tag = case_tag(case)

    tag_counts = {}
    for case in open_cases:
        tag = case_tag(case)
        if tag:
            tag_counts[tag] = tag_counts.get(tag, 0) + 1
    most_reported = max(tag_counts, key=tag_counts.get) if tag_counts else None

    last_report = None
    for case in all_reports:
        if last_report is None or case["created_at"] > last_report:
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
        "highest_risk_tag": highest_risk_tag,
        "most_reported": most_reported,
        "last_report": last_report,
        "fixed_last_30_days": fixed_last_30_days,
    }


@router.get("/dashboard/api/map-data")
def map_data():
    hotspot_ids = sample_data.get_hotspot_landmark_ids()
    return [landmark_summary(landmark, hotspot_ids) for landmark in sample_data.LANDMARKS]
