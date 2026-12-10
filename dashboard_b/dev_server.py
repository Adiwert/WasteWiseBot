"""
Dev server to test the WhatsApp bot + Dashboard B together,
until the tech lead's main app exists.

Run from the main WasteWiseBot folder (not inside dashboard_b):
    uvicorn dashboard_b.dev_server:app --reload

Then:
    1. Send a test report to the bot at http://127.0.0.1:8000/docs  (POST /chat)
    2. See it at http://127.0.0.1:8000/dashboard-b/cases
"""

from bot_whatsapp.main import app          # the bot's app (its /chat and /reports routes)
from dashboard_b.routes import router      # Dashboard B pages

app.include_router(router)
