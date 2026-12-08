
from fastapi import FastAPI, Form, File, UploadFile
from pathlib import Path
from datetime import datetime
from uuid import uuid4
import json
import threading

from bot_whatsapp.messages import (
    CANCEL_WORDS, GREETING_WORDS, LANGUAGE_CODES, LANGUAGE_MENU, LANGUAGE_WORDS,
    MESSAGES, NO_WORDS, YES_WORDS,
)

app = FastAPI(title="WasteWise Desa Mentari")

# Temporary landmarks for testing
LANDMARKS = {
    "1": "Block A",
    "2": "Block B",
    "3": "Playground",
    "4": "Main Entrance",
    "5": "Community Hall",
    "6": "Waste Collection Area"
}

# Create folders for photos and reports
BASE_DIR = Path(__file__).resolve().parent
PHOTO_DIR = BASE_DIR / "photos"
REPORT_DIR = BASE_DIR / "reports"

PHOTO_DIR.mkdir(exist_ok=True)
REPORT_DIR.mkdir(exist_ok=True)

# Store each user's conversation progress
sessions = {}

# each number's chosen language ("en", "ms" or "zh"), kept even after a report is done
languages = {}


def text(user_id, key, **values):
    language = languages.get(user_id, "en")
    return MESSAGES[key][language].format(**values)


# added by dashboard a to plug in gemini.
# runs in the background after the reply is sent, then adds the ai's answer to the saved report
def tag_report(report_path, photo_data):
    from ai_evaluation.tagger import tag_image_bytes
    from ai_evaluation.risk import risk_score, NICE_NAMES

    tag = tag_image_bytes(photo_data)
    risk = risk_score(tag)

    report = json.loads(report_path.read_text(encoding="utf-8"))
    report["ai_tag"] = tag["label"]
    report["ai_confidence"] = tag["confidence"]
    report["ai_reason"] = tag["reason"]
    report["needs_review"] = tag["needs_review"]
    report["size"] = tag["size"]
    report["standing_water"] = tag["standing_water"]
    report["risk_score"] = risk["score"]
    report["risk_level"] = risk["level"]
    if tag["label"] in NICE_NAMES:
        report["waste_type"] = NICE_NAMES[tag["label"]]
    report_path.write_text(json.dumps(report, indent=4), encoding="utf-8")


@app.get("/")
def home():
    return {
        "project": "WasteWise Desa Mentari",
        "status": "Online",
        "message": "Welcome to WasteWise Chatbot!"
    }


@app.post("/chat")
def chat(
    user_id: str = Form("test-user"),
    message: str = Form(""),
    photo: UploadFile | None = File(None)
):

    message = message.strip().lower()

    # ask for a language once per number, then remember it
    if user_id not in languages:
        if message in LANGUAGE_CODES:
            languages[user_id] = LANGUAGE_CODES[message]
            return {"reply": text(user_id, "welcome")}
        return {"reply": LANGUAGE_MENU}

    if message in LANGUAGE_WORDS:
        languages.pop(user_id, None)
        sessions.pop(user_id, None)
        return {"reply": LANGUAGE_MENU}

    # Create a new conversation
    if user_id not in sessions:
        sessions[user_id] = {
            "stage": "waiting_photo"
        }

    session = sessions[user_id]

    # Cancel a report
    if message in CANCEL_WORDS:
        sessions.pop(user_id, None)
        return {"reply": text(user_id, "cancelled")}

    # STAGE 1: Receive a waste photo
    if session["stage"] == "waiting_photo":

        if photo and photo.filename:

            photo_data = photo.file.read(
                5 * 1024 * 1024 + 1
            )

            if len(photo_data) > 5 * 1024 * 1024:
                return {"reply": text(user_id, "photo_too_large")}

            if photo_data.startswith(b"\xff\xd8\xff"):
                extension = ".jpg"
            elif photo_data.startswith(b"\x89PNG\r\n\x1a\n"):
                extension = ".png"
            else:
                return {"reply": text(user_id, "wrong_photo_type")}

            session["photo_data"] = photo_data
            session["extension"] = extension
            session["stage"] = "waiting_location"

            locations = "\n".join(
                f"{number}. {name}"
                for number, name in LANDMARKS.items()
            )

            return {"reply": text(user_id, "photo_received", locations=locations)}

        if message in GREETING_WORDS:
            return {"reply": text(user_id, "welcome")}

        return {"reply": text(user_id, "off_topic")}

    # STAGE 2: Select a landmark
    if session["stage"] == "waiting_location":

        if message not in LANDMARKS:
            return {"reply": text(user_id, "invalid_location", last=len(LANDMARKS))}

        session["location"] = LANDMARKS[message]
        session["stage"] = "waiting_confirmation"

        return {"reply": text(user_id, "confirm", location=session["location"])}

    # STAGE 3: Confirm the report
    if session["stage"] == "waiting_confirmation":

        if message in NO_WORDS:
            sessions.pop(user_id, None)
            return {"reply": text(user_id, "cancelled_at_confirm")}

        if message in YES_WORDS:

            report_id = "WW-" + uuid4().hex[:12].upper()

            photo_name = (
                report_id + session["extension"]
            )

            photo_path = PHOTO_DIR / photo_name

            photo_path.write_bytes(
                session["photo_data"]
            )

            report = {
                "report_id": report_id,
                "location": session["location"],
                "photo": photo_name,
                "status": "New",
                "date": datetime.now().astimezone().isoformat(),
                "language": languages.get(user_id, "en")
            }

            report_path = REPORT_DIR / (
                report_id + ".json"
            )

            report_path.write_text(
                json.dumps(report, indent=4),
                encoding="utf-8"
            )

            # added by dashboard a: let gemini tag it without making the resident wait
            threading.Thread(
                target=tag_report, args=(report_path, session["photo_data"]), daemon=True
            ).start()

            sessions.pop(user_id, None)

            return {
                "reply": text(user_id, "submitted", report_id=report_id, location=report["location"]),
                "report": report
            }

        return {"reply": text(user_id, "ask_yes_no")}


# View all submitted reports for local testing
@app.get("/reports")
def get_reports():

    reports = []

    for file in sorted(REPORT_DIR.glob("*.json")):
        report = json.loads(
            file.read_text(encoding="utf-8")
        )

        reports.append(report)

    return {
        "total_reports": len(reports),
        "reports": reports
    }
