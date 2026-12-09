"""WasteWise WhatsApp adapter. Run separately from the local main API."""
import os
import re
from io import BytesIO
from threading import Lock
from urllib.parse import urlsplit
from collections import OrderedDict

import requests
from fastapi import FastAPI, Request, HTTPException, Response
from fastapi.concurrency import run_in_threadpool
from starlette.datastructures import UploadFile
from twilio.request_validator import RequestValidator
from twilio.twiml.messaging_response import MessagingResponse
from main import chat

app = FastAPI(title="WasteWise WhatsApp", docs_url=None, redoc_url=None, openapi_url=None)
SID = os.environ.get("TWILIO_ACCOUNT_SID", "")
TOKEN = os.environ.get("TWILIO_AUTH_TOKEN", "")
URL = os.environ.get("TWILIO_WEBHOOK_URL", "")
MODE = os.environ.get("WASTEWISE_REPLY_MODE", "trial")
LIMIT = 5 * 1024 * 1024
lock = Lock()
seen = OrderedDict()


def download_photo(url):
    parsed = urlsplit(url)
    path = rf"/2010-04-01/Accounts/{re.escape(SID)}/Messages/[A-Za-z0-9]+/Media/[A-Za-z0-9]+(?:\.json)?"
    if parsed.scheme != "https" or parsed.netloc != "api.twilio.com" or not re.fullmatch(path, parsed.path):
        raise ValueError("Unexpected media URL")
    with requests.get(url, auth=(SID, TOKEN), stream=True, timeout=(4, 8)) as response:
        response.raise_for_status()
        content = bytearray()
        for chunk in response.iter_content(65536):
            content.extend(chunk)
            if len(content) > LIMIT:
                raise ValueError("Photo too large")
    return UploadFile(filename="whatsapp-photo", file=BytesIO(content))


def handle(form):
    sender = str(form.get("From", ""))
    if not re.fullmatch(r"whatsapp:\+[0-9]{7,15}", sender):
        raise HTTPException(400, "Invalid sender")
    mid = str(form.get("MessageSid", ""))
    if not mid:
        raise HTTPException(400, "Missing message ID")
    with lock:
        if mid in seen:
            return seen[mid]
        photo = None
        try:
            if form.get("MediaUrl0"):
                if form.get("MediaContentType0") not in ("image/jpeg", "image/png"):
                    reply = "Please upload a JPG or PNG photograph."
                else:
                    photo = download_photo(str(form["MediaUrl0"]))
                    reply = chat(user_id=sender, message=str(form.get("Body", "")), photo=photo)["reply"]
            else:
                reply = chat(user_id=sender, message=str(form.get("Body", "")), photo=None)["reply"]
        except ValueError:
            reply = "Unable to accept this photo. Please send a JPG or PNG under 5 MB."
        except requests.RequestException:
            reply = "Unable to retrieve your photo. Please try again."
        finally:
            if photo is not None:
                photo.file.close()
        seen[mid] = reply
        if len(seen) > 1000:
            seen.popitem(last=False)
        return reply


@app.get("/")
def health():
    return {"status": "online", "reply_mode": MODE, "configured": bool(SID and TOKEN and URL)}


@app.post("/whatsapp")
async def whatsapp(request: Request):
    if not (SID and TOKEN and URL):
        raise HTTPException(503, "Webhook credentials not configured")
    form = await request.form()
    if not RequestValidator(TOKEN).validate(URL, form, request.headers.get("X-Twilio-Signature", "")):
        raise HTTPException(403, "Invalid Twilio signature")
    if form.get("AccountSid") != SID:
        raise HTTPException(403, "Unexpected account")
    reply = await run_in_threadpool(handle, form)
    if MODE == "twiml":
        response = MessagingResponse()
        response.message(reply)
        return Response(str(response), media_type="application/xml")
    # Limited trial: process the input and show the intended reply locally.
    print("WasteWise intended reply:", reply, flush=True)
    return Response(status_code=204)
