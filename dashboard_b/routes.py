"""
Dashboard B routes: case detail page, closing flow and monthly council report.

Connected to the WhatsApp bot: reads the reports the bot saves in
bot_whatsapp/reports/*.json (photos in bot_whatsapp/photos/).
When the tech lead's database exists, only the load/save functions below need changing.

All routes are on one APIRouter, so the tech lead can add them to the main app with:
    from dashboard_b.routes import router as dashboard_b_router
    app.include_router(dashboard_b_router)

URLs:
    /dashboard-b/cases                 list of all cases (links to each case)
    /dashboard-b/cases/{report_id}     case detail page + closing form
    /dashboard-b/api/cases/{report_id} the same case as JSON
    /dashboard-b/reports/monthly       monthly council report (Save as PDF)
    /dashboard-b/photos/{file}         serves report photos
"""

import json
import os
import shutil
from datetime import datetime
from html import escape

from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse, HTMLResponse, RedirectResponse

router = APIRouter()

# Folders, worked out from this file's location so it works from any start folder
ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REPORT_DIR = os.path.join(ROOT_DIR, "bot_whatsapp", "reports")
PHOTO_DIR = os.path.join(ROOT_DIR, "bot_whatsapp", "photos")
os.makedirs(REPORT_DIR, exist_ok=True)
os.makedirs(PHOTO_DIR, exist_ok=True)

WASTE_TYPES = ["Illegal dumping", "Bulky waste", "Overflowing bin",
               "Littering", "Drain blockage", "Not rubbish"]

STATUS_COLOURS = {"New": "#d9534f", "Assigned": "#f0ad4e", "Escalated": "#8e44ad",
                  "Resolved": "#5cb85c", "Returned": "#337ab7"}


# ---------------------------------------------------------------------------
# Data: read and write the bot's report files
# (swap these two functions for database calls later)
# ---------------------------------------------------------------------------

def load_reports():
    reports = []
    for name in sorted(os.listdir(REPORT_DIR)):
        if name.endswith(".json"):
            with open(os.path.join(REPORT_DIR, name), encoding="utf-8") as f:
                reports.append(json.load(f))
    return sorted(reports, key=lambda r: r.get("date", ""), reverse=True)


def load_report(report_id):
    path = os.path.join(REPORT_DIR, os.path.basename(report_id) + ".json")
    if not os.path.isfile(path):
        return None
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def save_report(report):
    path = os.path.join(REPORT_DIR, os.path.basename(report["report_id"]) + ".json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=4)


def nice_date(iso_text):
    """'2026-12-08T17:03:00+08:00' -> '2026-12-08 17:03'"""
    if not iso_text:
        return "-"
    return iso_text.replace("T", " ")[:16]


PAGE_STYLE = """
    body { font-family: Arial, sans-serif; background: #f4f4f4; margin: 0; padding: 20px; color: #222; }
    .card { max-width: 700px; margin: auto; background: white; border-radius: 10px;
            box-shadow: 0 2px 8px rgba(0,0,0,0.1); overflow: hidden; }
    .photos { display: flex; gap: 4px; }
    figure { margin: 0; flex: 1; }
    figure img { width: 100%; height: 300px; object-fit: cover; display: block; background: #eee; }
    figcaption { text-align: center; font-size: 13px; color: #555; padding: 4px; }
    .info, .box { padding: 20px; }
    .box { border-top: 1px solid #eee; }
    .box label { display: block; margin-top: 12px; color: #555; font-size: 14px; }
    .box button { margin-top: 16px; background: #5cb85c; color: white; border: none;
                  padding: 10px 18px; border-radius: 6px; font-size: 15px; cursor: pointer; }
    h1 { margin-top: 0; }
    .status { display: inline-block; padding: 4px 12px; border-radius: 12px; color: white; font-weight: bold; }
    .row { margin: 10px 0; }
    .label { color: #777; font-size: 14px; }
    table { width: 100%; border-collapse: collapse; background: white; }
    th, td { border: 1px solid #ddd; padding: 8px; text-align: left; }
    th { background: #f4f4f4; }
    a { color: #2a6db0; }
"""


def status_badge(status):
    colour = STATUS_COLOURS.get(status, "#777")
    return f'<span class="status" style="background:{colour}">{escape(status)}</span>'


# ---------------------------------------------------------------------------
# Pages
# ---------------------------------------------------------------------------

@router.get("/dashboard-b/photos/{file_name}")
def photo(file_name: str):
    path = os.path.join(PHOTO_DIR, os.path.basename(file_name))
    if not os.path.isfile(path):
        raise HTTPException(status_code=404)
    return FileResponse(path)


@router.get("/dashboard-b/api/cases/{report_id}")
def case_data(report_id: str):
    report = load_report(report_id)
    if report is None:
        raise HTTPException(status_code=404, detail="Case not found")
    return report


@router.get("/dashboard-b/cases", response_class=HTMLResponse)
def case_list():
    rows = "".join(
        f"<tr><td><a href='/dashboard-b/cases/{escape(r['report_id'])}'>{escape(r['report_id'])}</a></td>"
        f"<td>{nice_date(r.get('date'))}</td><td>{escape(r.get('location', '-'))}</td>"
        f"<td>{escape(r.get('waste_type', 'Not tagged yet'))}</td><td>{status_badge(r.get('status', 'New'))}</td></tr>"
        for r in load_reports()
    ) or "<tr><td colspan='5'>No reports yet. Send one through the bot.</td></tr>"
    return f"""<!DOCTYPE html><html><head><meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>All cases - WasteWise</title><style>{PAGE_STYLE}</style></head><body>
    <div style="max-width:900px;margin:auto">
    <h1>All cases</h1>
    <p><a href="/dashboard-b/reports/monthly">Monthly council report</a></p>
    <table><tr><th>Case</th><th>Reported</th><th>Location</th><th>Waste type</th><th>Status</th></tr>
    {rows}</table></div></body></html>"""


@router.get("/dashboard-b/cases/{report_id}", response_class=HTMLResponse)
def case_detail(report_id: str):
    r = load_report(report_id)
    if r is None:
        return HTMLResponse("<h1>Case not found</h1><a href='/dashboard-b/cases'>Back to all cases</a>",
                            status_code=404)

    status = r.get("status", "New")
    waste_type = r.get("waste_type", "Not tagged yet")

    # Photo history: before photo, plus after photo once closed
    photos = f"<figure><img src='/dashboard-b/photos/{escape(r['photo'])}'><figcaption>Before ({nice_date(r.get('date'))})</figcaption></figure>"
    if r.get("after_photo"):
        photos += f"<figure><img src='/dashboard-b/photos/{escape(r['after_photo'])}'><figcaption>After ({nice_date(r.get('closed_at'))})</figcaption></figure>"

    # Closing form, only while the case is open
    if status != "Resolved":
        options = "".join(f"<option {'selected' if t == waste_type else ''}>{t}</option>" for t in WASTE_TYPES)
        close_box = f"""
        <div class="box"><h2>Close this case</h2>
        <form action="/dashboard-b/cases/{escape(r['report_id'])}/close" method="post" enctype="multipart/form-data">
            <label>After-photo (spot cleaned)</label>
            <input type="file" name="after_photo" accept="image/*" required>
            <label>Waste type (fix it if the label is wrong)</label>
            <select name="waste_type">{options}</select>
            <button type="submit">Mark as Resolved</button>
        </form></div>"""
    else:
        close_box = '<div class="box" style="color:#5cb85c;font-weight:bold">This case is resolved.</div>'

    return f"""<!DOCTYPE html><html><head><meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Case {escape(r['report_id'])} - WasteWise</title><style>{PAGE_STYLE}</style></head><body>
    <div class="card">
        <div class="photos">{photos}</div>
        <div class="info">
            <h1>Case {escape(r['report_id'])}</h1>
            <div class="row">{status_badge(status)}</div>
            <div class="row"><div class="label">Location</div>{escape(r.get('location', '-'))}</div>
            <div class="row"><div class="label">Waste type</div>{escape(waste_type)}</div>
            <div class="row"><div class="label">Reported at</div>{nice_date(r.get('date'))}</div>
        </div>
        {close_box}
    </div>
    <p style="text-align:center"><a href="/dashboard-b/cases">Back to all cases</a></p>
    </body></html>"""


@router.post("/dashboard-b/cases/{report_id}/close")
def close_case(report_id: str, after_photo: UploadFile = File(...), waste_type: str = Form(...)):
    r = load_report(report_id)
    if r is None:
        raise HTTPException(status_code=404, detail="Case not found")

    extension = os.path.splitext(after_photo.filename or "")[1].lower()
    if extension not in (".jpg", ".jpeg", ".png", ".webp"):
        extension = ".jpg"
    file_name = f"{r['report_id']}_after{extension}"
    with open(os.path.join(PHOTO_DIR, file_name), "wb") as f:
        shutil.copyfileobj(after_photo.file, f)

    r["after_photo"] = file_name
    if waste_type in WASTE_TYPES:
        r["waste_type"] = waste_type
    r["status"] = "Resolved"
    r["closed_at"] = datetime.now().astimezone().isoformat()
    save_report(r)

    return RedirectResponse(f"/dashboard-b/cases/{r['report_id']}", status_code=303)


@router.get("/dashboard-b/reports/monthly", response_class=HTMLResponse)
def monthly_report(month: str = ""):
    if not month:
        month = datetime.now().strftime("%Y-%m")
    cases = [r for r in load_reports() if r.get("date", "").startswith(month)]

    def count_by(key, default):
        counts = {}
        for r in cases:
            value = r.get(key) or default
            counts[value] = counts.get(value, 0) + 1
        return sorted(counts.items(), key=lambda item: item[1], reverse=True)

    def table(title, heading, rows):
        body = "".join(f"<tr><td>{escape(n)}</td><td>{c}</td></tr>" for n, c in rows) or "<tr><td colspan='2'>None</td></tr>"
        return f"<h2>{title}</h2><table><tr><th>{heading}</th><th>Cases</th></tr>{body}</table>"

    resolved = sum(1 for r in cases if r.get("status") == "Resolved")
    case_rows = "".join(
        f"<tr><td>{escape(r['report_id'])}</td><td>{nice_date(r.get('date'))}</td><td>{escape(r.get('location', '-'))}</td>"
        f"<td>{escape(r.get('waste_type', 'Not tagged yet'))}</td><td>{escape(r.get('status', 'New'))}</td></tr>"
        for r in sorted(cases, key=lambda r: r.get("date", ""))
    ) or "<tr><td colspan='5'>No cases this month</td></tr>"

    return f"""<!DOCTYPE html><html><head><meta charset="utf-8">
    <title>WasteWise Monthly Report {escape(month)}</title>
    <style>{PAGE_STYLE}
        body {{ background: white; max-width: 800px; margin: 30px auto; }}
        .summary {{ display: flex; gap: 12px; margin: 20px 0; }}
        .sbox {{ flex: 1; border: 1px solid #ddd; border-radius: 8px; padding: 12px; text-align: center; }}
        .sbox b {{ display: block; font-size: 28px; }}
        table {{ margin-bottom: 20px; }}
        @media print {{ .pick {{ display: none; }} }}
    </style></head><body>
    <h1>WasteWise Desa Mentari: Monthly Report</h1>
    <p style="color:#666">Month: {escape(month)} | For: Majlis Bandaraya Petaling Jaya (MBPJ) and JMB/MC</p>
    <form class="pick" method="get">
        Month: <input type="month" name="month" value="{escape(month)}">
        <button type="submit">Show</button>
        <button type="button" onclick="window.print()">Save as PDF</button>
    </form>
    <div class="summary">
        <div class="sbox"><b>{len(cases)}</b>Total reports</div>
        <div class="sbox"><b>{resolved}</b>Resolved</div>
        <div class="sbox"><b>{len(cases) - resolved}</b>Still open</div>
    </div>
    {table("Cases by status", "Status", count_by("status", "New"))}
    {table("Cases by waste type", "Waste type", count_by("waste_type", "Not tagged yet"))}
    {table("Cases by location", "Location", count_by("location", "-"))}
    <h2>All cases</h2>
    <table><tr><th>Case</th><th>Reported</th><th>Location</th><th>Waste type</th><th>Status</th></tr>{case_rows}</table>
    <p style="color:#999;font-size:12px">Generated by WasteWise on {datetime.now().strftime("%Y-%m-%d %H:%M")}.</p>
    </body></html>"""
