"""WasteWise WhatsApp adapter: real WhatsApp messages through the Twilio sandbox.

Owner: bot and WhatsApp (Naik). The tech lead turned it into a router of the main app
(it used to be a second server) and let it work out the webhook URL by itself.

Twilio calls POST /whatsapp for every message a resident sends to the sandbox number.
This file only does the Twilio parts:
    1. check the request really comes from our Twilio account (signature check)
    2. download the photo from Twilio, if there is one
    3. pass the message to the bot (bot_whatsapp/main.py: handle_message)
    4. send the bot's reply back as TwiML, which Twilio delivers on WhatsApp

Setup steps (Twilio sandbox, ngrok tunnel, .env) are in docs/SETUP_GUIDE.md.
"""

import re
from collections import OrderedDict
from threading import Lock
from urllib.parse import urlsplit

import requests
from fastapi import APIRouter, HTTPException, Request, Response
from fastapi.concurrency import run_in_threadpool
from twilio.request_validator import RequestValidator
from twilio.twiml.messaging_response import MessagingResponse

from bot_whatsapp.main import handle_message
from core import config

router = APIRouter()

PHOTO_TYPES = ("image/jpeg", "image/png")
lock = Lock()
seen = OrderedDict()   # Twilio retries slow requests: answer each MessageSid only once


def download_photo(url):
    """Fetch the photo from Twilio (only from our own account's media URLs)."""
    sid = config.TWILIO_ACCOUNT_SID
    parsed = urlsplit(url)
    path = rf"/2010-04-01/Accounts/{re.escape(sid)}/Messages/[A-Za-z0-9]+/Media/[A-Za-z0-9]+(?:\.json)?"
    if parsed.scheme != "https" or parsed.netloc != "api.twilio.com" or not re.fullmatch(path, parsed.path):
        raise ValueError("Unexpected media URL")
    with requests.get(url, auth=(sid, config.TWILIO_AUTH_TOKEN), stream=True, timeout=(4, 8)) as response:
        response.raise_for_status()
        content = bytearray()
        for chunk in response.iter_content(65536):
            content.extend(chunk)
            if len(content) > config.MAX_PHOTO_BYTES:
                raise ValueError("Photo too large")
    return bytes(content)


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
    body = str(form.get("Body", ""))
    try:
        if form.get("MediaUrl0"):
            if form.get("MediaContentType0") not in PHOTO_TYPES:
                reply = "Please upload a JPG or PNG photograph."
            else:
                photo = download_photo(str(form["MediaUrl0"]))
                reply = handle_message(sender, body, photo, source="whatsapp")
        else:
            reply = handle_message(sender, body, None, source="whatsapp")
    except ValueError:
        reply = "Unable to accept this photo. Please send a JPG or PNG under 5 MB."
    except requests.RequestException:
        reply = "Unable to retrieve your photo. Please try again."
    with lock:
        seen[mid] = reply
        if len(seen) > 1000:
            seen.popitem(last=False)
    return reply


def webhook_url(request: Request):
    """The exact public URL Twilio called (needed for the signature check).
    Uses TWILIO_WEBHOOK_URL from .env if set, otherwise rebuilds it from the
    headers ngrok / Cloudflare add, so a new ngrok URL needs no .env change."""
    if config.TWILIO_WEBHOOK_URL:
        return config.TWILIO_WEBHOOK_URL
    proto = request.headers.get("x-forwarded-proto", request.url.scheme).split(",")[0].strip()
    host = request.headers.get("x-forwarded-host", request.headers.get("host", "")).split(",")[0].strip()
    url = f"{proto}://{host}{request.url.path}"
    if request.url.query:
        url += "?" + request.url.query
    return url


@router.get("/whatsapp")
def health():
    return {"status": "online", "reply_mode": config.REPLY_MODE, "configured": config.twilio_ready()}


@router.post("/whatsapp")
async def whatsapp(request: Request):
    if not config.twilio_ready():
        raise HTTPException(503, "Twilio credentials are not set in .env")
    form = await request.form()
    signature = request.headers.get("X-Twilio-Signature", "")
    if not RequestValidator(config.TWILIO_AUTH_TOKEN).validate(webhook_url(request), dict(form), signature):
        raise HTTPException(403, "Invalid Twilio signature")
    if form.get("AccountSid") != config.TWILIO_ACCOUNT_SID:
        raise HTTPException(403, "Unexpected account")
    reply = await run_in_threadpool(handle, form)
    response = MessagingResponse()
    if config.REPLY_MODE == "twiml":
        response.message(reply)
    else:
        # "log" mode: process the message but don't spend trial credit on the reply.
        print("WasteWise intended reply:", reply, flush=True)
    return Response(str(response), media_type="application/xml")
