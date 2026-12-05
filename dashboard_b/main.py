import os
import shutil
from datetime import datetime

from fastapi import FastAPI, File, Form, UploadFile
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles

app = FastAPI()

app.mount("/photos", StaticFiles(directory="photos"), name="photos")

WASTE_TYPES = [
    "Illegal dumping",
    "Bulky waste",
    "Overflowing bin",
    "Littering",
    "Drain blockage",
    "Not rubbish",
]

STATUS_COLOURS = {
    "New": "#d9534f",
    "Assigned": "#f0ad4e",
    "Escalated": "#8e44ad",
    "Resolved": "#5cb85c",
    "Returned": "#337ab7",
}

sample_reports = {
    1: {"id": 1, "photo": "dumping_slope.jpg", "landmark": "Grass slope near Block A",
        "waste_type": "Illegal dumping", "date_time": "2026-11-12 09:30", "status": "New",
        "after_photo": None, "closed_at": None},
    2: {"id": 2, "photo": "bags_roadside.jpg", "landmark": "Main road near Block B",
        "waste_type": "Bulky waste", "date_time": "2026-11-12 10:15", "status": "Assigned",
        "after_photo": None, "closed_at": None},
    3: {"id": 3, "photo": "bin_area_litter.jpg", "landmark": "Bin area near Block C",
        "waste_type": "Littering", "date_time": "2026-11-13 08:45", "status": "New",
        "after_photo": None, "closed_at": None},
    4: {"id": 4, "photo": "dumping_field.jpg", "landmark": "Open field between blocks",
        "waste_type": "Illegal dumping", "date_time": "2026-11-13 17:20", "status": "New",
        "after_photo": None, "closed_at": None},
}


@app.get("/")
def home():
    return {"message": "Dashboard B is alive!"}


@app.get("/api/cases/{case_id}")
def case_data(case_id: int):
    report = sample_reports.get(case_id)
    if report is None:
        return {"error": "Case not found"}
    return report


@app.get("/cases/{case_id}", response_class=HTMLResponse)
def case_detail(case_id: int):
    report = sample_reports.get(case_id)
    if report is None:
        return HTMLResponse("<h1>Case not found</h1><a href='/cases/1'>Back to case 1</a>", status_code=404)

    colour = STATUS_COLOURS.get(report["status"], "#777")

    if report["after_photo"]:
        photos_html = f"""
        <div class="photos">
            <figure><img src="/photos/{report["photo"]}"><figcaption>Before ({report["date_time"]})</figcaption></figure>
            <figure><img src="/photos/{report["after_photo"]}"><figcaption>After ({report["closed_at"]})</figcaption></figure>
        </div>"""
    else:
        photos_html = f"""
        <div class="photos">
            <figure><img src="/photos/{report["photo"]}"><figcaption>Before ({report["date_time"]})</figcaption></figure>
        </div>"""

    if report["status"] != "Resolved":
        options = "".join(
            f'<option {"selected" if t == report["waste_type"] else ""}>{t}</option>' for t in WASTE_TYPES
        )
        close_html = f"""
        <div class="close-box">
            <h2>Close this case</h2>
            <form action="/cases/{report["id"]}/close" method="post" enctype="multipart/form-data">
                <label>After-photo (spot cleaned)</label>
                <input type="file" name="after_photo" accept="image/*" required>
                <label>Waste type (fix it if the label is wrong)</label>
                <select name="waste_type">{options}</select>
                <button type="submit">Mark as Resolved</button>
            </form>
        </div>"""
    else:
        close_html = '<div class="close-box done">This case is resolved.</div>'

    return f"""
    <!DOCTYPE html>
    <html>
    <head>
        <meta charset="utf-8">
        <meta name="viewport" content="width=device-width, initial-scale=1">
        <title>Case #{report["id"]} - WasteWise</title>
        <style>
            body {{ font-family: Arial, sans-serif; background: #f4f4f4; margin: 0; padding: 20px; }}
            .card {{ max-width: 700px; margin: auto; background: white; border-radius: 10px;
                     box-shadow: 0 2px 8px rgba(0,0,0,0.1); overflow: hidden; }}
            .photos {{ display: flex; gap: 4px; }}
            figure {{ margin: 0; flex: 1; }}
            figure img {{ width: 100%; height: 300px; object-fit: cover; display: block; }}
            figcaption {{ text-align: center; font-size: 13px; color: #555; padding: 4px; }}
            .info {{ padding: 20px; }}
            h1 {{ margin-top: 0; }}
            .status {{ display: inline-block; padding: 4px 12px; border-radius: 12px;
                       color: white; background: {colour}; font-weight: bold; }}
            .row {{ margin: 10px 0; }}
            .label {{ color: #777; font-size: 14px; }}
            .close-box {{ border-top: 1px solid #eee; padding: 20px; }}
            .close-box label {{ display: block; margin-top: 12px; color: #555; font-size: 14px; }}
            .close-box select, .close-box input {{ margin-top: 4px; }}
            .close-box button {{ margin-top: 16px; background: #5cb85c; color: white; border: none;
                                 padding: 10px 18px; border-radius: 6px; font-size: 15px; cursor: pointer; }}
            .done {{ color: #5cb85c; font-weight: bold; }}
            .nav {{ text-align: center; margin-top: 15px; }}
            .nav a {{ margin: 0 10px; }}
        </style>
    </head>
    <body>
        <div class="card">
            {photos_html}
            <div class="info">
                <h1>Case #{report["id"]}</h1>
                <div class="row"><span class="status">{report["status"]}</span></div>
                <div class="row"><div class="label">Location</div>{report["landmark"]}</div>
                <div class="row"><div class="label">Waste type</div>{report["waste_type"]}</div>
                <div class="row"><div class="label">Reported at</div>{report["date_time"]}</div>
            </div>
            {close_html}
        </div>
        <div class="nav">
            <a href="/cases/{report["id"] - 1}">Previous case</a>
            <a href="/cases/{report["id"] + 1}">Next case</a>
        </div>
    </body>
    </html>
    """


@app.post("/cases/{case_id}/close")
def close_case(case_id: int, after_photo: UploadFile = File(...), waste_type: str = Form(...)):
    report = sample_reports.get(case_id)
    if report is None:
        return HTMLResponse("<h1>Case not found</h1>", status_code=404)

    extension = os.path.splitext(after_photo.filename)[1].lower() or ".jpg"
    filename = f"after_{case_id}{extension}"
    with open(os.path.join("photos", filename), "wb") as f:
        shutil.copyfileobj(after_photo.file, f)

    report["after_photo"] = filename
    if waste_type in WASTE_TYPES:
        report["waste_type"] = waste_type
    report["status"] = "Resolved"
    report["closed_at"] = datetime.now().strftime("%Y-%m-%d %H:%M")

    return RedirectResponse(f"/cases/{case_id}", status_code=303)

# Monthly council report: a printable summary page.
# Open it in the browser and use "Save as PDF" (Cmd + P) to get the PDF.
@app.get("/reports/monthly", response_class=HTMLResponse)
def monthly_report(month: str = ""):
    # month looks like "2026-11". If none is given, use the current month.
    if not month:
        month = datetime.now().strftime("%Y-%m")

    cases = [r for r in sample_reports.values() if r["date_time"].startswith(month)]

    # Count cases by status, waste type and location
    def count_by(key):
        counts = {}
        for r in cases:
            counts[r[key]] = counts.get(r[key], 0) + 1
        return sorted(counts.items(), key=lambda item: item[1], reverse=True)

    def table(title, rows):
        body = "".join(f"<tr><td>{name}</td><td>{n}</td></tr>" for name, n in rows) or "<tr><td colspan='2'>None</td></tr>"
        return f"<h2>{title}</h2><table><tr><th>{title.split(' by ')[-1].capitalize()}</th><th>Cases</th></tr>{body}</table>"

    resolved = sum(1 for r in cases if r["status"] == "Resolved")
    case_rows = "".join(
        f"<tr><td>#{r['id']}</td><td>{r['date_time']}</td><td>{r['landmark']}</td>"
        f"<td>{r['waste_type']}</td><td>{r['status']}</td></tr>"
        for r in sorted(cases, key=lambda r: r["date_time"])
    ) or "<tr><td colspan='5'>No cases this month</td></tr>"

    return f"""
    <!DOCTYPE html>
    <html>
    <head>
        <meta charset="utf-8">
        <title>WasteWise Monthly Report {month}</title>
        <style>
            body {{ font-family: Arial, sans-serif; max-width: 800px; margin: 30px auto; padding: 0 20px; color: #222; }}
            h1 {{ margin-bottom: 0; }}
            .sub {{ color: #666; margin-top: 4px; }}
            .summary {{ display: flex; gap: 12px; margin: 20px 0; }}
            .box {{ flex: 1; border: 1px solid #ddd; border-radius: 8px; padding: 12px; text-align: center; }}
            .box b {{ display: block; font-size: 28px; }}
            table {{ width: 100%; border-collapse: collapse; margin-bottom: 20px; }}
            th, td {{ border: 1px solid #ddd; padding: 8px; text-align: left; }}
            th {{ background: #f4f4f4; }}
            .note {{ color: #999; font-size: 12px; }}
            .print {{ padding: 8px 16px; font-size: 15px; cursor: pointer; }}
            @media print {{ .print, .pick {{ display: none; }} }}
        </style>
    </head>
    <body>
        <h1>WasteWise Desa Mentari: Monthly Report</h1>
        <p class="sub">Month: {month} | For: Majlis Bandaraya Petaling Jaya (MBPJ) and JMB/MC</p>
        <form class="pick" method="get">
            Month: <input type="month" name="month" value="{month}">
            <button type="submit">Show</button>
            <button type="button" class="print" onclick="window.print()">Save as PDF</button>
        </form>
        <div class="summary">
            <div class="box"><b>{len(cases)}</b>Total reports</div>
            <div class="box"><b>{resolved}</b>Resolved</div>
            <div class="box"><b>{len(cases) - resolved}</b>Still open</div>
        </div>
        {table("Cases by status", count_by("status"))}
        {table("Cases by waste type", count_by("waste_type"))}
        {table("Cases by location", count_by("landmark"))}
        <h2>All cases</h2>
        <table>
            <tr><th>Case</th><th>Reported</th><th>Location</th><th>Waste type</th><th>Status</th></tr>
            {case_rows}
        </table>
        <p class="note">Generated by WasteWise on {datetime.now().strftime("%Y-%m-%d %H:%M")}. Prototype: sample data.</p>
    </body>
    </html>
    """
