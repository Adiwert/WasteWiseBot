"""
core/config.py - every setting for the whole app, read once from the .env file.

Owner: tech lead (Stewart). Other modules import settings from here instead of
reading .env themselves, so there is one place to change things.

Copy .env.example to .env and fill it in. .env is in .gitignore: API keys never go
to GitHub. Every setting has a safe default, so the app also runs with no .env at all
(fake WhatsApp page only, no AI tagging, no real WhatsApp messages).
"""

import os
from datetime import datetime, timedelta, timezone
from pathlib import Path

from dotenv import load_dotenv

ROOT_DIR = Path(__file__).resolve().parent.parent

# The main .env lives in the project folder. Darv's tagger used ai_evaluation/.env,
# so a key kept there still works.
load_dotenv(ROOT_DIR / ".env")
load_dotenv(ROOT_DIR / "ai_evaluation" / ".env")


def _text(name, default=""):
    return os.getenv(name, default).strip()


def _bool(name, default=False):
    value = os.getenv(name)
    if value is None or value.strip() == "":
        return default
    return value.strip().lower() in ("1", "true", "yes", "on")


def _int(name, default):
    try:
        return int(os.getenv(name, default))
    except ValueError:
        return default


def _list(name):
    return [part.strip() for part in os.getenv(name, "").split(",") if part.strip()]


# ---- Files ------------------------------------------------------------------
# Everything the app writes (database and photos) goes in data/, which is not committed.
DATA_DIR = Path(_text("WASTEWISE_DATA_DIR") or ROOT_DIR / "data")
DB_PATH = DATA_DIR / "wastewise.db"
PHOTO_DIR = DATA_DIR / "photos"
SEED_PHOTO_DIR = ROOT_DIR / "seed" / "photos"
LANDMARKS_CSV = ROOT_DIR / "seed" / "landmarks.csv"

# ---- Time -------------------------------------------------------------------
# Malaysia is UTC+8 all year (no daylight saving), so a fixed offset is enough and
# works on Windows without installing time zone data.
TZ = timezone(timedelta(hours=_int("TZ_OFFSET_HOURS", 8)))


def now():
    """Current local time without time zone info, e.g. 2026-12-10 15:30:00."""
    return datetime.now(TZ).replace(tzinfo=None, microsecond=0)


def now_iso():
    return now().isoformat(timespec="seconds")


# ---- Rules (from the project plan) ------------------------------------------
DUPLICATE_WINDOW_HOURS = _int("DUPLICATE_WINDOW_HOURS", 48)   # same spot + same problem within 48 h
SAME_PHOTO_WINDOW_DAYS = _int("SAME_PHOTO_WINDOW_DAYS", 7)    # the exact same photo sent again
HOTSPOT_MIN_CASES = _int("HOTSPOT_MIN_CASES", 3)              # 3+ cases ...
HOTSPOT_WINDOW_DAYS = _int("HOTSPOT_WINDOW_DAYS", 7)          # ... at one landmark in 7 days
# The "returned within 14 days" rule lives in ai_evaluation/recurrence.py (Darv).

MAX_PHOTO_BYTES = 5 * 1024 * 1024

# ---- Photo check (Gemini or the simulated demo version) ----------------------
GEMINI_API_KEY = _text("GEMINI_API_KEY")
# AI_TAGGING:
#   "auto" (default) = real Gemini when a key is set, otherwise the simulated photo check
#   "demo"           = always the simulated photo check (dummy prototype, no internet needed)
#   "off"            = no photo check; the JMB/MC sets every label by hand
AI_TAGGING = _text("AI_TAGGING", "auto").lower()
# How long the simulated photo check "thinks", so the step is visible on the demo screen.
DEMO_AI_DELAY_SECONDS = float(os.getenv("DEMO_AI_DELAY_SECONDS", "1.4"))


def ai_mode():
    if AI_TAGGING == "off":
        return "off"
    if AI_TAGGING == "demo" or not GEMINI_API_KEY:
        return "demo"
    return "gemini"


def ai_enabled():
    return ai_mode() != "off"


# ---- WhatsApp (Twilio) ------------------------------------------------------
TWILIO_ACCOUNT_SID = _text("TWILIO_ACCOUNT_SID")
TWILIO_AUTH_TOKEN = _text("TWILIO_AUTH_TOKEN")
TWILIO_WHATSAPP_FROM = _text("TWILIO_WHATSAPP_FROM", "whatsapp:+14155238886")  # Twilio sandbox number
# The public webhook URL Twilio calls, e.g. https://abc.ngrok-free.app/whatsapp
# Leave empty and the app works it out from the request (handy when the ngrok URL changes).
TWILIO_WEBHOOK_URL = _text("TWILIO_WEBHOOK_URL")
TWILIO_SANDBOX_JOIN_CODE = _text("TWILIO_SANDBOX_JOIN_CODE")  # e.g. "join happy-tiger" (for the booth QR code)
# "twiml" = reply on WhatsApp; "log" = only print the reply (saves trial credit while testing)
REPLY_MODE = _text("WASTEWISE_REPLY_MODE", "twiml").lower()

# JMB/MC numbers that get alerts, comma separated: whatsapp:+60123456789,whatsapp:+60198765432
JMB_ALERT_NUMBERS = _list("JMB_ALERT_NUMBERS")
# Pretend JMB/MC phone shown on the fake WhatsApp page, so alerts can be demoed without Twilio.
DEMO_JMB_NUMBER = _text("DEMO_JMB_NUMBER", "whatsapp:+60100000099")
# Numbers starting with this are fake (fake WhatsApp page): never sent through Twilio.
DEMO_NUMBER_PREFIX = "whatsapp:+6010000"
# Twilio allows about 1 message per 3 seconds on WhatsApp.
MESSAGE_SPACING_SECONDS = float(os.getenv("MESSAGE_SPACING_SECONDS", "3"))
# Send notifications in the same thread (used by the tests).
NOTIFY_SYNC = _bool("NOTIFY_SYNC", False)


def twilio_ready():
    return bool(TWILIO_ACCOUNT_SID and TWILIO_AUTH_TOKEN)


# ---- Dashboard and privacy --------------------------------------------------
# Link put in JMB/MC alerts. On Render it is the site's own address (RENDER_EXTERNAL_URL).
DASHBOARD_URL = (_text("DASHBOARD_URL") or _text("RENDER_EXTERNAL_URL") or "http://localhost:8000").rstrip("/")
# Public demo website (Render): anyone with the link can use it, so the dashboard is reachable from
# the internet, visitors can only use the sample photos (no uploads), and the after-photo is the
# demo one. The data is pretend and starts fresh whenever the site restarts.
PUBLIC_DEMO = _bool("PUBLIC_DEMO", False)
# When the app is reachable through ngrok/Cloudflare, only the WhatsApp webhook is public.
# Set to true only if you really want the dashboard on the internet (there is no login).
ALLOW_REMOTE_DASHBOARD = _bool("ALLOW_REMOTE_DASHBOARD", False)
# Set by "python run.py --lan": phones on the same Wi-Fi can open the resident demo phone.
LAN_MODE = _bool("WASTEWISE_LAN", False)
PORT = _int("WASTEWISE_PORT", 8000)
# A brand-new, empty database gets the demo cases from core/seed.py on first start.
AUTO_DEMO_DATA = _bool("AUTO_DEMO_DATA", True)
# Phone numbers are stored only as a salted hash. Set your own random text in .env
# and keep it the same, otherwise residents' language choices are forgotten.
PHONE_HASH_SALT = _text("PHONE_HASH_SALT", "wastewise-desa-mentari-dev-salt")
