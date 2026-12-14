# all of dashboard a's pages and apis live here.
# the tech lead plugs them into the main app (app.py) with:
#     from dashboard_a.routes import router as dashboard_a_router
#     app.include_router(dashboard_a_router)
#
# integration changes (tech lead): reports now go into the sqlite database through
# core/cases.py, hotspots come from the real rule, the temp echo webhook is replaced by
# a fake twilio webhook that talks to the real bot, the fake whatsapp page can show
# alerts and closing messages (fake inbox), and there is a booth page with the qr code.

import os
import uuid
from datetime import timedelta
from html import escape
from io import BytesIO

from fastapi import APIRouter, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, Response

from core import cases, config, notify
from dashboard_a import data

router = APIRouter()

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
STATIC_DIR = os.path.join(BASE_DIR, "static")
# photos sent from the fake page in twilio mode (kept out of git, in data/)
UPLOAD_DIR = str(config.DATA_DIR / "fake_uploads")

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


@router.get("/dev/fake-numbers")
def fake_numbers():
    # the numbers in the "from" menu, plus the pretend jmb/mc phone that gets the alerts
    residents = [f"whatsapp:+6010000000{n}" for n in range(1, 6)]
    return {"residents": residents, "jmb": config.DEMO_JMB_NUMBER}


@router.get("/dev/fake-inbox")
def fake_inbox(number: str, after: int = 0):
    # messages the system sent to this fake number on its own (alerts, closing messages).
    # the page asks every few seconds and shows new ones as bot bubbles
    if not number.startswith(config.DEMO_NUMBER_PREFIX):
        raise HTTPException(status_code=400, detail="Only fake numbers have an inbox here.")
    return {"messages": notify.inbox(number, after), "latest": notify.latest_id()}


@router.post("/dev/fake-upload")
async def fake_upload(request: Request, photo: UploadFile = File(...)):
    # twilio hands the bot a link to the photo, so in twilio mode we save it here and pass the link on
    extension = ALLOWED_TYPES.get(photo.content_type)
    if extension is None:
        return Response("Only JPG, PNG or WEBP photos are allowed.", status_code=400)

    os.makedirs(UPLOAD_DIR, exist_ok=True)
    filename = uuid.uuid4().hex + extension
    with open(os.path.join(UPLOAD_DIR, filename), "wb") as f:
        f.write(await photo.read())

    url = f"{request.base_url}dev/uploads/{filename}"
    return {"url": url, "content_type": photo.content_type}


@router.get("/dev/uploads/{filename}")
def uploaded_photo(filename: str):
    return FileResponse(safe_file(UPLOAD_DIR, filename))


# twilio mode of the fake page: sends the same form fields twilio sends and gets twiml back,
# but talks to the real bot (replaces the old temp echo webhook).
# no signature check, so it only works on the laptop (see core/access.py)
@router.post("/dev/fake-twilio-webhook")
def fake_twilio_webhook(
    From: str = Form(...),
    Body: str = Form(""),
    NumMedia: int = Form(0),
    MediaUrl0: str = Form(None),
    MediaContentType0: str = Form(None),
):
    from bot_whatsapp.main import handle_message

    photo_data = None
    if NumMedia > 0 and MediaUrl0:
        photo_path = safe_file(UPLOAD_DIR, os.path.basename(MediaUrl0))
        with open(photo_path, "rb") as f:
            photo_data = f.read()
    reply = handle_message(From, Body, photo_data, source="fake")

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


def landmark_summary(landmark, all_cases, hotspot_counts):
    all_reports = [c for c in all_cases if c["landmark_id"] == landmark["id"]]
    cases_here = [c for c in all_reports if c["duplicate_of"] is None]
    open_cases = [c for c in cases_here if c["status"] in OPEN_STATUSES]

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

    thirty_days_ago = (config.now() - timedelta(days=30)).isoformat(timespec="minutes")
    fixed_last_30_days = len([
        c for c in cases_here
        if c["status"] == "Resolved" and c["resolved_at"] and c["resolved_at"] >= thirty_days_ago
    ])

    return {
        "id": landmark["id"],
        "number": landmark["number"],
        "name": landmark["name"],
        "lat": landmark["lat"],
        "lng": landmark["lng"],
        "owner": landmark["owner"],
        "near_drain": bool(landmark["near_drain"]),
        "open_cases": len(open_cases),
        "hotspot": landmark["id"] in hotspot_counts,
        "hotspot_cases": hotspot_counts.get(landmark["id"], 0),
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
    hotspot_counts = data.get_hotspot_counts()
    return [landmark_summary(landmark, all_cases, hotspot_counts) for landmark in data.get_landmarks()]


# ---- assisted report form ----
# for a jmb/mc member or block rep reporting on behalf of a resident without a smartphone.
# saves the report through core/cases.py like the bot does, so it gets the same
# gemini tag, duplicate check, risk score and alerts.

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

    photo_data = None
    if photo is not None and photo.filename:
        if config.PUBLIC_DEMO:   # public demo website: no photos from strangers
            raise HTTPException(status_code=400, detail="The public demo doesn't take photo uploads. Send the report without one.")
        if ALLOWED_TYPES.get(photo.content_type) is None:
            raise HTTPException(status_code=400, detail="Only JPG, PNG or WEBP photos are allowed.")
        photo_data = await photo.read()
        if len(photo_data) > config.MAX_PHOTO_BYTES:
            raise HTTPException(status_code=400, detail="Photo too large. Maximum size is 5 MB.")

    try:
        case = cases.create_report(source="assisted", landmark_id=landmark["id"],
                                   photo_bytes=photo_data, description=description)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    return {"report_id": case["ref"], "location": landmark["name"], "has_photo": photo_data is not None,
            "ai_on": cases.ai_available()}


# ---- booth page (demo day) ----
# big qr code: visitors scan it, join the twilio sandbox, send a photo and watch it appear on the map

@router.get("/booth")
def booth_page():
    return FileResponse(os.path.join(STATIC_DIR, "booth.html"))


def sandbox_link():
    number = config.TWILIO_WHATSAPP_FROM.replace("whatsapp:", "").replace("+", "")
    join = config.TWILIO_SANDBOX_JOIN_CODE
    if join and not join.lower().startswith("join "):
        join = "join " + join
    if not join:
        return None
    return f"https://wa.me/{number}?text={join.replace(' ', '%20')}"


@router.get("/booth/info")
def booth_info():
    from core.demo import phone_link

    return {"link": sandbox_link(), "join_text": config.TWILIO_SANDBOX_JOIN_CODE,
            "number": config.TWILIO_WHATSAPP_FROM.replace("whatsapp:", ""), "phone": phone_link()}


@router.get("/booth/qr.svg")
def booth_qr(target: str = "whatsapp"):
    # target=whatsapp: join the real twilio sandbox; target=phone: open the demo resident phone on the same wi-fi
    if target == "phone":
        from core.demo import phone_link

        link = phone_link()["url"]
    else:
        link = sandbox_link()
    if link is None:
        raise HTTPException(status_code=404, detail="Set TWILIO_SANDBOX_JOIN_CODE in .env")
    import qrcode
    import qrcode.image.svg

    image = qrcode.make(link, image_factory=qrcode.image.svg.SvgPathImage, box_size=20, border=2)
    out = BytesIO()
    image.save(out)
    return Response(out.getvalue(), media_type="image/svg+xml")
