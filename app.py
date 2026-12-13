"""
app.py - the one WasteWise app: bot, WhatsApp webhook, dashboards and API on one port.

Owner: tech lead (Stewart). Start it with:

    python run.py                 (or: python -m uvicorn app:app --reload)

then open http://localhost:8000 for links to every page.

Who owns what:
    bot_whatsapp/   bot conversation, Twilio webhook, messages      Naik (+ Goyu: languages)
    ai_evaluation/  Gemini tagging, risk score, recurrence, accuracy Darv
    dashboard_a/    fake WhatsApp page, live map, assisted form       Goyu
    dashboard_b/    case list and detail, closing flow, monthly PDF   Michael
    core/           database, duplicate and hotspot rules, alerts    Stewart (tech lead)
    seed/           landmark list and sample photos                  Kai Hong (content)
"""

import sys
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles

from bot_whatsapp.main import router as bot_router
from bot_whatsapp.whatsapp import router as whatsapp_router
from core import access, config, db
from core.api import router as api_router
from core.demo import router as demo_router
from core.seed import add_demo_cases, sync_landmarks
from dashboard_a.routes import router as dashboard_a_router
from dashboard_b.routes import router as dashboard_b_router


@asynccontextmanager
async def lifespan(app):
    db.init_db()
    sync_landmarks()
    # prototype: a brand-new database starts with demo cases, so every page has something to show
    if config.AUTO_DEMO_DATA and not db.query_one("SELECT 1 AS x FROM cases LIMIT 1"):
        add_demo_cases()
    print_banner()
    yield


# Windows terminals that aren't UTF-8 can't print Tamil or Chinese: print a stand-in instead of crashing.
for stream in (sys.stdout, sys.stderr):
    if hasattr(stream, "reconfigure"):
        stream.reconfigure(errors="backslashreplace")

app = FastAPI(title="WasteWise Desa Mentari", lifespan=lifespan)
app.middleware("http")(access.local_only_middleware)

app.include_router(bot_router)
app.include_router(whatsapp_router)
app.include_router(dashboard_a_router)
app.include_router(dashboard_b_router)
app.include_router(api_router)
app.include_router(demo_router)
# shared look: theme.css, fonts and the demo screen's files (web/static)
app.mount("/static", StaticFiles(directory=config.ROOT_DIR / "web" / "static"), name="static")


@app.get("/health")
def health():
    return {"project": "WasteWise Desa Mentari", "status": "online",
            "photo_check": config.ai_mode(), "twilio": config.twilio_ready()}


@app.get("/favicon.ico")
def favicon():
    return RedirectResponse("/static/favicon.svg")


@app.get("/")
def home():
    # the demo screen is the front door of the prototype
    return RedirectResponse("/demo")


def print_banner():
    print("\n  WasteWise Desa Mentari is running")
    photo_check = {"demo": "simulated (dummy prototype, no API key needed)", "gemini": "real Gemini",
                   "off": "off"}[config.ai_mode()]
    print(f"  Demo screen:    {config.DASHBOARD_URL}/demo")
    print(f"  Dashboard:      {config.DASHBOARD_URL}/dashboard-b/cases")
    print(f"  Photo check:    {photo_check}")
    print(f"  Real WhatsApp:  {'Twilio set up, webhook = <your tunnel URL>/whatsapp' if config.twilio_ready() else 'off (no Twilio keys in .env)'}")
    print(f"  Database:       {config.DB_PATH}\n", flush=True)
