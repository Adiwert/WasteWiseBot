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
from fastapi.responses import HTMLResponse

from bot_whatsapp.main import router as bot_router
from bot_whatsapp.whatsapp import router as whatsapp_router
from core import access, cases, config, db
from core.api import router as api_router
from core.seed import sync_landmarks
from dashboard_a.routes import router as dashboard_a_router
from dashboard_b.routes import layout
from dashboard_b.routes import router as dashboard_b_router


@asynccontextmanager
async def lifespan(app):
    db.init_db()
    sync_landmarks()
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


@app.get("/health")
def health():
    return {"project": "WasteWise Desa Mentari", "status": "online",
            "ai_tagging": cases.ai_available(), "twilio": config.twilio_ready()}


@app.get("/", response_class=HTMLResponse)
def home():
    def item(href, title, text):
        return (f'<a class="card stat" href="{href}" style="display:block;color:inherit">'
                f'<div style="font-weight:bold;color:#008069">{title}</div><div class="lbl">{text}</div></a>')
    ai = "on" if cases.ai_available() else "off (add GEMINI_API_KEY to .env)"
    twilio = "set up" if config.twilio_ready() else "not set up (fake WhatsApp page only)"
    body = f"""
    <div class="card" style="padding:20px;margin-bottom:16px">
      <h1 style="margin:0;font-size:22px">Mentari CleanWatch</h1>
      <div class="muted" style="margin-top:4px">AI tagging: {ai} &middot; Real WhatsApp: {twilio}</div>
    </div>
    <div class="stats">
      {item("/dev/fake-whatsapp", "Fake WhatsApp", "Send a report like a resident (also the demo backup)")}
      {item("/dashboard/map", "Live map", "Landmark pins, open cases and hotspots")}
      {item("/dashboard-b/cases", "Cases", "Sorted by health risk; assign, escalate, close")}
      {item("/dashboard/assisted-report", "Assisted report", "For residents without a smartphone")}
      {item("/dashboard-b/reports/monthly", "Monthly report", "For MBPJ and the JMB/MC (Save as PDF)")}
      {item("/booth", "Booth screen", "QR code to join + live map, for Demo Day")}
      {item("/api/stats", "Success indicators", "Numbers for the evaluation (JSON)")}
      {item("/docs", "API docs", "Every endpoint, for developers")}
    </div>"""
    return layout("Home", "", body)


def print_banner():
    print("\n  WasteWise Desa Mentari is running")
    print(f"  Home page:      {config.DASHBOARD_URL}/")
    print(f"  Fake WhatsApp:  {config.DASHBOARD_URL}/dev/fake-whatsapp")
    print(f"  AI tagging:     {'on' if cases.ai_available() else 'off (no GEMINI_API_KEY in .env)'}")
    print(f"  Real WhatsApp:  {'Twilio set up, webhook = <your tunnel URL>/whatsapp' if config.twilio_ready() else 'off (no Twilio keys in .env)'}")
    print(f"  Database:       {config.DB_PATH}\n", flush=True)
