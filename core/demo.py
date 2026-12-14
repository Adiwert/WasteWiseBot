"""
core/demo.py - the live demo screen: resident phone, case journey and JMB/MC phone.

Owner: tech lead (Stewart). Everything here is the dummy prototype: no Twilio, no real
phones. The two phones on screen use the same bot, database, rules and messages as the
real system would, so what they show is what residents and the JMB/MC would see.

    /demo                       the demo screen (both phones + case journey)
    /demo/resident              just the resident phone (open it on a phone on the same Wi-Fi)
    /demo/api/samples           sample photos residents can "take"
    /demo/api/chat              a message from the resident phone
    /demo/api/journey/{ref}     one case's journey, step by step
    /demo/api/jmb/{ref}/{what}  JMB/MC phone buttons: assign, escalate, clear
    /demo/api/reset             start the demo again with fresh demo data
    /demo/api/phone-link        address of /demo/resident for the booth QR code
"""

import io
import re
import socket
from functools import lru_cache

from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse, Response
from PIL import Image, ImageDraw, ImageFont

from core import cases, config, db, demo_ai, journey, notify, privacy, seed

router = APIRouter()

WEB_DIR = config.ROOT_DIR / "web"
RESIDENT = "whatsapp:+60100000001"
NO_UPLOADS = "The public demo only uses the sample photos. Tap the clip and pick one."


@router.get("/demo")
def demo_page():
    return FileResponse(WEB_DIR / "demo.html")


@router.get("/demo/resident")
def resident_page():
    return FileResponse(WEB_DIR / "demo.html")


@router.get("/demo/api/setup")
def setup():
    return {"resident": RESIDENT, "jmb": config.DEMO_JMB_NUMBER, "photo_check": config.ai_mode(),
            "public": config.PUBLIC_DEMO,
            "landmarks": [{"number": l["number"], "name": l["name"]} for l in cases.get_landmarks()]}


@router.get("/demo/api/samples")
def samples():
    return [{"name": name, "caption": s["caption"], "url": f"/demo/samples/{name}"}
            for name, s in demo_ai.SAMPLES.items()]


@lru_cache(maxsize=8)
def _thumbnail(name):
    image = Image.open(config.SEED_PHOTO_DIR / name).convert("RGB")
    image.thumbnail((480, 480))
    out = io.BytesIO()
    image.save(out, format="JPEG", quality=80)
    return out.getvalue()


@router.get("/demo/samples/{name}")
def sample_image(name: str):
    if name not in demo_ai.SAMPLES:
        raise HTTPException(status_code=404)
    return Response(_thumbnail(name), media_type="image/jpeg")


@router.post("/demo/api/chat")
def chat(user_id: str = Form(RESIDENT), message: str = Form(""), sample: str = Form(""),
         photo: UploadFile | None = File(None)):
    from bot_whatsapp.main import handle_message

    if not user_id.startswith(config.DEMO_NUMBER_PREFIX):
        raise HTTPException(status_code=400, detail="The demo only uses pretend phone numbers.")
    photo_data = None
    if sample:
        try:
            photo_data = demo_ai.sample_photo(sample)
        except ValueError:
            raise HTTPException(status_code=400, detail="Unknown sample photo")
    elif photo is not None and photo.filename:
        if config.PUBLIC_DEMO:
            raise HTTPException(status_code=403, detail=NO_UPLOADS)
        photo_data = photo.file.read(config.MAX_PHOTO_BYTES + 1)
    reply = handle_message(user_id, message, photo_data, source="fake")
    refs = re.findall(r"WW-\d{4,}", reply)
    submitted = bool(refs) and any(word in reply for word in ("submitted", "dihantar", "提交", "சமர்ப்பிக்கப்பட்டது"))
    return {"reply": reply, "case": refs[-1] if submitted else None}


@router.get("/demo/api/inbox")
def inbox(number: str, after: int = 0):
    if not number.startswith(config.DEMO_NUMBER_PREFIX):
        raise HTTPException(status_code=400, detail="Only pretend numbers have an inbox here.")
    messages = notify.inbox(number, after)
    for message in messages:
        found = re.search(r"WW-\d{4,}", message["body"])
        message["case"] = found.group(0) if found else None
        if message["case"]:
            case = cases.get_case(message["case"])
            message["case_status"] = case["status"] if case else None
    return {"messages": messages, "latest": notify.latest_id()}


@router.get("/demo/api/journey/{ref}")
def case_journey(ref: str):
    case = cases.get_case(ref)
    if case is None:
        raise HTTPException(status_code=404, detail="Case not found")
    path = journey.build(case)
    after = next((p["file_name"] for p in case["photos"] if p["kind"] == "after"), None)
    return {
        "ref": case["ref"], "status": case["status"], "place": case["landmark"]["name"],
        "place_number": case["landmark"]["number"], "owner": case["landmark"]["owner"],
        "tag_name": case["tag_name"], "risk_score": case["risk_score"], "risk_level": case["risk_level"],
        "photo": f"/dashboard-b/photos/{case['photo']}" if case["photo"] else None,
        "after_photo": f"/dashboard-b/photos/{after}" if after else None,
        "duplicate_of": case["duplicate_of_ref"], "created_at": case["created_at"],
        "steps": path["steps"], "complete": path["complete"],
    }


ACTIONS = {
    "assign": "assigned to the cleaning contractor",
    "escalate": "escalated to MBPJ (council)",
    "clear": "marked as cleared",
}


@router.post("/demo/api/jmb/{ref}/{action}")
def jmb_action(ref: str, action: str):
    """The buttons under an alert on the JMB/MC phone."""
    if action not in ACTIONS:
        raise HTTPException(status_code=404)
    try:
        if action == "assign":
            cases.assign(ref, "Cleaning contractor")
        elif action == "escalate":
            cases.escalate(ref, "Escalated from the JMB/MC phone")
        else:
            cases.resolve(ref, after_photo())
    except LookupError:
        raise HTTPException(status_code=404, detail="Case not found")
    except ValueError as e:
        raise HTTPException(status_code=409, detail=str(e))
    case = cases.get_case(ref)
    text = f"Done: {case['ref']} {ACTIONS[action]}."
    if action == "clear":
        reporters = len(db.query("SELECT DISTINCT reporter_hash FROM cases WHERE (id = ? OR duplicate_of = ?) "
                                 "AND reporter_hash IS NOT NULL", (case["id"], case["id"])))
        text += (f" {reporters} resident{'s' if reporters != 1 else ''} sent the closing message."
                 if reporters else " Nobody to message: it was an assisted report.")
    notify.alert_jmb("update", text, case_id=case["id"], landmark_id=case["landmark_id"])
    return {"ok": True, "status": case["status"], "message": text}


@router.post("/demo/api/reset")
def reset():
    """Fresh demo: delete every case and add the demo data again."""
    from bot_whatsapp import main as bot

    seed.reset_cases()
    seed.add_demo_cases()
    bot.sessions.clear()
    privacy.forget_all()
    return {"ok": True, "latest": notify.latest_id()}


def lan_address():
    """This laptop's address on the Wi-Fi, which phones on the same network can open."""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("10.255.255.255", 1))   # no packet is sent; it just picks the Wi-Fi card
            return s.getsockname()[0]
    except OSError:
        return "127.0.0.1"


@router.get("/demo/api/phone-link")
def phone_link():
    if config.PUBLIC_DEMO:   # public website: any phone can open it, on Wi-Fi or mobile data
        return {"url": f"{config.DASHBOARD_URL}/demo/resident", "lan": True, "public": True}
    return {"url": f"http://{lan_address()}:{config.PORT}/demo/resident", "lan": config.LAN_MODE, "public": False}


@lru_cache(maxsize=1)
def after_photo():
    """Stand-in after-photo for the demo (the real JMB/MC would take a photo of the cleaned spot)."""
    width, height = 1200, 900
    image = Image.new("RGB", (width, height), (227, 230, 224))
    draw = ImageDraw.Draw(image)
    for x in range(0, width, 40):              # concrete-slab joints
        draw.line([(x, 0), (x, height)], fill=(214, 218, 211), width=1)
    draw.rounded_rectangle([450, 230, 750, 530], radius=40, fill=(11, 107, 67))
    draw.line([(520, 385), (585, 450), (690, 320)], fill="white", width=34, joint="curve")
    try:
        big, small = ImageFont.load_default(size=56), ImageFont.load_default(size=30)
    except TypeError:                          # very old Pillow
        big = small = ImageFont.load_default()
    draw.text((width / 2, 620), "Spot cleared", fill=(23, 35, 28), font=big, anchor="mm")
    draw.text((width / 2, 690), "Demo after-photo. In real use the JMB/MC takes a photo here.",
              fill=(78, 90, 82), font=small, anchor="mm")
    out = io.BytesIO()
    image.save(out, format="JPEG", quality=88)
    return out.getvalue()
