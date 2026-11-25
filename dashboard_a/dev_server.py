"""
Dev server for Dashboard A ONLY - for testing before the main app exists.
The real app belongs to the tech lead; they just include our router (see routes.py).

Run from the main WasteWiseBot folder (not inside dashboard_a):
    dashboard_a/.venv/bin/uvicorn dashboard_a.dev_server:app --reload --port 8001
Then open:
    http://localhost:8001/dev/fake-whatsapp
    http://localhost:8001/dashboard/map
"""

from fastapi import FastAPI

from dashboard_a.routes import router

app = FastAPI()
app.include_router(router)
