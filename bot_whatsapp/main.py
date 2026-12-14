"""
bot_whatsapp/main.py - the WasteWise bot conversation.

Owners: bot and WhatsApp (Naik) wrote the conversation; Dashboard A (Goyu) added the
languages and the Gemini step; the tech lead (Stewart) moved storage to the SQLite
database and added the not-rubbish check, pending updates and the JMB/MC "status" reply.

One function, handle_message(), runs the whole conversation. Two doors lead to it:
    POST /chat       the fake WhatsApp page and local testing (this file)
    POST /whatsapp   real WhatsApp through Twilio (bot_whatsapp/whatsapp.py)

Conversation (one report):
    choose language (first time only) -> photo -> landmark number -> YES / NO -> saved
    "cancel" at any time stops; "0" brings back the language menu; a new photo starts over.

The bot only takes rubbish reports (WhatsApp does not allow general chatbots), so
anything else gets the "I can only take rubbish reports" reply.
"""

import threading
from concurrent.futures import TimeoutError as FutureTimeout

from fastapi import APIRouter, File, Form, UploadFile

from bot_whatsapp.messages import (
    CANCEL_WORDS, GREETING_WORDS, LANGUAGE_CODES, LANGUAGE_MENU, LANGUAGE_WORDS,
    MESSAGES, NO_WORDS, YES_WORDS,
)
from core import cases, config, notify, privacy

router = APIRouter()

# Each person's place in the conversation, in memory, keyed by the anonymous hash
# (not the phone number). A half-finished report is lost if the server restarts.
sessions = {}
_user_locks = {}            # one lock per person, so two quick messages from one phone run in order
_locks_lock = threading.Lock()

# How long to wait for Gemini when the resident says YES (Twilio gives us 15 seconds).
WAIT_FOR_TAG_SECONDS = 4


def text(language, key, **values):
    messages = MESSAGES[key]
    return messages.get(language or "en", messages["en"]).format(**values)


def landmark_menu():
    return "\n".join(f"{l['number']}. {l['name']}" for l in cases.get_landmarks())


def confident_not_rubbish(tag_future):
    """True when Gemini has finished and is sure the photo shows no rubbish problem.
    If Gemini is unsure (needs_review) we take the report and let the JMB/MC decide."""
    if tag_future is None or not tag_future.done():
        return False
    tag = tag_future.result()
    return tag.get("label") == "not_rubbish" and not tag.get("needs_review")


def check_photo(photo_data):
    """None if the photo is fine, otherwise the message key to reply with."""
    if len(photo_data) > config.MAX_PHOTO_BYTES:
        return "photo_too_large"
    if cases.photo_extension(photo_data) not in (".jpg", ".png"):
        return "wrong_photo_type"
    return None


def jmb_summary():
    open_cases = cases.list_cases()
    open_cases = [c for c in open_cases if c["is_open"]]
    high = sum(1 for c in open_cases if c["risk_level"] == "High")
    landmarks = {l["id"]: l["name"] for l in cases.get_landmarks(active_only=False)}
    spots = ", ".join(f"{landmarks.get(lid, lid)} ({n})" for lid, n in cases.current_hotspots().items()) or "none"
    return (f"WasteWise status\nOpen cases: {len(open_cases)} ({high} high risk)\n"
            f"Hotspots (last {config.HOTSPOT_WINDOW_DAYS} days): {spots}\n"
            f"Dashboard: {config.DASHBOARD_URL}/dashboard-b/cases\n\n"
            "Alerts stay on while this phone messages the bot at least once every 24 hours.")


def handle_message(sender, message="", photo_data=None, source="whatsapp"):
    """Run one step of the conversation and return the reply text."""
    reporter_hash = privacy.remember(sender)
    with _locks_lock:
        user_lock = _user_locks.setdefault(reporter_hash, threading.Lock())
    with user_lock:
        reply = _converse(sender, reporter_hash, (message or "").strip(), photo_data, source)
    # Closing messages we couldn't send earlier (e.g. more than 24 hours since they wrote)
    pending = notify.take_pending(reporter_hash)
    return "\n\n".join(pending + [reply]) if pending else reply


def _converse(sender, reporter_hash, message, photo_data, source):
    lower = message.lower()
    language = cases.get_language(reporter_hash)
    session = sessions.get(reporter_hash)

    # The JMB/MC phone can ask for a quick summary (and keep Twilio's 24-hour window open).
    if lower == "status" and notify.is_jmb_number(sender):
        return jmb_summary()

    # Ask for a language once per number, then remember it (in the database, by hash).
    if language is None or (session and session["stage"] == "choosing_language"):
        session = session or {}
        if lower in LANGUAGE_CODES:
            language = LANGUAGE_CODES[lower]
            cases.set_language(reporter_hash, language)
            if session.get("photo_data"):
                # They sent a photo before choosing a language: carry on with it.
                session["stage"] = "waiting_location"
                sessions[reporter_hash] = session
                return text(language, "photo_received", locations=landmark_menu())
            sessions.pop(reporter_hash, None)
            return text(language, "welcome")
        session["stage"] = "choosing_language"
        if photo_data is not None and check_photo(photo_data) is None:
            session["photo_data"] = photo_data
            session["tag_future"] = cases.start_tagging(photo_data)
        sessions[reporter_hash] = session
        return LANGUAGE_MENU

    if lower in LANGUAGE_WORDS:
        sessions[reporter_hash] = {"stage": "choosing_language"}
        return LANGUAGE_MENU

    cases.touch_reporter(reporter_hash)

    # Cancel a report
    if lower in CANCEL_WORDS:
        sessions.pop(reporter_hash, None)
        return text(language, "cancelled")

    # A photo at any point starts a new report
    if photo_data is not None:
        problem = check_photo(photo_data)
        if problem:
            return text(language, problem)
        sessions[reporter_hash] = {"stage": "waiting_location", "photo_data": photo_data,
                                   "tag_future": cases.start_tagging(photo_data)}
        return text(language, "photo_received", locations=landmark_menu())

    if session is None:
        session = sessions[reporter_hash] = {"stage": "waiting_photo"}

    # STAGE 1: waiting for a waste photo
    if session["stage"] == "waiting_photo":
        if lower in GREETING_WORDS:
            return text(language, "welcome")
        return text(language, "off_topic")

    # STAGE 2: select a landmark
    if session["stage"] == "waiting_location":
        landmark = cases.landmark_by_number(lower)
        if landmark is None:
            return text(language, "invalid_location", last=len(cases.get_landmarks()))
        if confident_not_rubbish(session.get("tag_future")):
            sessions.pop(reporter_hash, None)
            return text(language, "not_rubbish")
        session["landmark"] = landmark
        session["stage"] = "waiting_confirmation"
        return text(language, "confirm", location=landmark["name"])

    # STAGE 3: confirm the report
    if session["stage"] == "waiting_confirmation":
        if lower in NO_WORDS:
            sessions.pop(reporter_hash, None)
            return text(language, "cancelled_at_confirm")

        if lower in YES_WORDS:
            future = session.get("tag_future")
            if future is not None and not future.done():
                try:
                    future.result(timeout=WAIT_FOR_TAG_SECONDS)
                except FutureTimeout:
                    pass  # still tagging: save now, the tag is added in the background
            if confident_not_rubbish(future):
                sessions.pop(reporter_hash, None)
                return text(language, "not_rubbish")

            case = cases.create_report(
                source=source, landmark_id=session["landmark"]["id"], photo_bytes=session["photo_data"],
                reporter_hash=reporter_hash, language=language, tag_future=future)
            sessions.pop(reporter_hash, None)
            return text(language, "submitted", report_id=case["ref"], location=session["landmark"]["name"])

        return text(language, "ask_yes_no")

    sessions.pop(reporter_hash, None)
    return text(language, "off_topic")


# ---- The fake WhatsApp page talks to the bot here ---------------------------

@router.post("/chat")
def chat(
    user_id: str = Form("whatsapp:+60100000001"),
    message: str = Form(""),
    photo: UploadFile | None = File(None),
):
    photo_data = None
    if photo is not None and photo.filename:
        if config.PUBLIC_DEMO:   # public demo website: no photos from strangers
            return {"reply": "The public demo only uses the sample photos."}
        photo_data = photo.file.read(config.MAX_PHOTO_BYTES + 1)
    return {"reply": handle_message(user_id, message, photo_data, source="fake")}
