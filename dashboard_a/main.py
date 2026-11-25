"""
Dashboard A - FastAPI app.

Task 1: Fake WhatsApp page (for development and as the Demo Day offline backup).

Run from inside the dashboard_a folder:
    uvicorn main:app --reload --port 8001
Then open http://localhost:8001/fake-whatsapp
"""

import os
import uuid
from html import escape

from fastapi import FastAPI, File, Form, Request, UploadFile
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles

app = FastAPI()

# Folder paths are worked out from this file's location,
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
STATIC_DIR = os.path.join(BASE_DIR, "static")
UPLOAD_DIR = os.path.join(BASE_DIR, "uploads")  # gitignored - never commit photos
os.makedirs(UPLOAD_DIR, exist_ok=True)

# /static/... serves our HTML, CSS and JS. /uploads/... serves saved photos.
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
app.mount("/uploads", StaticFiles(directory=UPLOAD_DIR), name="uploads")

# Only these photo types are accepted, mapped to the file extension we save with.
ALLOWED_TYPES = {
    "image/jpeg": ".jpg",
    "image/png": ".png",
    "image/webp": ".webp",
}


@app.get("/fake-whatsapp")
def fake_whatsapp_page():
    return FileResponse(os.path.join(STATIC_DIR, "fake_whatsapp.html"))


@app.post("/fake-upload")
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
    url = f"{request.base_url}uploads/{filename}"
    return {"url": url, "content_type": photo.content_type}



# TEMPORARY - placeholder bot. DELETE when the real bot webhook exists.
@app.post("/temp-echo-webhook")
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
