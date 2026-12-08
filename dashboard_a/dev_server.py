# runs everything on one port until the tech lead's main app is ready:
# the whatsapp bot, dashboard b and our pages
#
# start it from the WasteWiseBot folder:
#     dashboard_a/.venv/bin/uvicorn dashboard_a.dev_server:app --reload --port 8001
#
# then open:
#     http://localhost:8001/dev/fake-whatsapp
#     http://localhost:8001/dashboard/map
#     http://localhost:8001/dashboard-b/cases

from bot_whatsapp.main import app
from dashboard_a.routes import router as dashboard_a_router
from dashboard_b.routes import router as dashboard_b_router

app.include_router(dashboard_b_router)
app.include_router(dashboard_a_router)
