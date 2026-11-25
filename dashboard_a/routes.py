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


@router.get("/dashboard/api/map-data")
def map_data():
    """
    One entry per landmark: where it is, how many open cases it has,
    and whether it's a hotspot. The map page asks for this every few seconds.
    """
    # Hotspots come from the tech lead's rule - we never work it out ourselves.
    hotspot_ids = sample_data.get_hotspot_landmark_ids()

    result = []
    for landmark in sample_data.LANDMARKS:
        # Count open cases here. Duplicates are skipped because they were
        # merged into another case (the duplicate rule belongs to the tech lead;
        # we only read its result from duplicate_of).
        open_cases = 0
        for case in sample_data.CASES:
            if (case["landmark_id"] == landmark["id"]
                    and case["status"] in OPEN_STATUSES
                    and case["duplicate_of"] is None):
                open_cases += 1

        result.append({
            "id": landmark["id"],
            "number": landmark["number"],
            "name": landmark["name"],
            "lat": landmark["lat"],
            "lng": landmark["lng"],
            "owner": landmark["owner"],
            "open_cases": open_cases,
            "hotspot": landmark["id"] in hotspot_ids,
        })
    return result
