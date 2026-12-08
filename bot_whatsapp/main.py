
from fastapi import FastAPI, Form, File, UploadFile
from pathlib import Path
from datetime import datetime
from uuid import uuid4
import json
import threading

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

    # Create a new conversation
    if user_id not in sessions:
        sessions[user_id] = {
            "stage": "waiting_photo"
        }

    session = sessions[user_id]

    # Cancel a report
    if message == "cancel":
        sessions.pop(user_id, None)

        return {
            "reply": "Report cancelled. Send a photo to start again."
        }

    # STAGE 1: Receive a waste photo
    if session["stage"] == "waiting_photo":

        if photo and photo.filename:

            photo_data = photo.file.read(
                5 * 1024 * 1024 + 1
            )

            if len(photo_data) > 5 * 1024 * 1024:
                return {
                    "reply": "Photo too large. Maximum size is 5 MB."
                }

            if photo_data.startswith(b"\xff\xd8\xff"):
                extension = ".jpg"
            elif photo_data.startswith(b"\x89PNG\r\n\x1a\n"):
                extension = ".png"
            else:
                return {
                    "reply": "Please upload a JPG or PNG photograph."
                }

            session["photo_data"] = photo_data
            session["extension"] = extension
            session["stage"] = "waiting_location"

            locations = "\n".join(
                f"{number}. {name}"
                for number, name in LANDMARKS.items()
            )

            return {
                "reply": (
                    "Photo received!\n"
                    "Please select the nearest landmark:\n\n"
                    + locations
                    + "\n\nReply with the location number."
                )
            }

        if message in ["hi", "hello", "start"]:
            return {
                "reply": (
                    "Welcome to WasteWise Desa Mentari!\n"
                    "Please send a photo of the waste problem."
                )
            }

        return {
            "reply": (
                "I can only take rubbish reports. "
                "Send a photo to start."
            )
        }

    # STAGE 2: Select a landmark
    if session["stage"] == "waiting_location":

        if message not in LANDMARKS:
            return {
                "reply": "Invalid location. Please select a number from 1 to 6."
            }

        session["location"] = LANDMARKS[message]
        session["stage"] = "waiting_confirmation"

        return {
            "reply": (
                "Please confirm your report.\n\n"
                f"Location: {session['location']}\n\n"
                "Reply YES to submit or NO to cancel."
            )
        }

    # STAGE 3: Confirm the report
    if session["stage"] == "waiting_confirmation":

        if message == "no":
            sessions.pop(user_id, None)

            return {
                "reply": "Report cancelled. Send another photo to start again."
            }

        if message == "yes":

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
                "date": datetime.now().astimezone().isoformat()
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
                "reply": (
                    "Report submitted successfully!\n\n"
                    f"Report ID: {report_id}\n"
                    f"Location: {report['location']}\n"
                    "Status: New\n\n"
                    "Thank you for keeping Desa Mentari clean!"
                ),
                "report": report
            }

        return {
            "reply": "Please reply YES to confirm or NO to cancel."
        }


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
