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

# Same colours as Dashboard A's map, so the whole dashboard looks like one system
STATUS_COLOURS = {"New": "#d93025", "Assigned": "#f29900", "Escalated": "#8e44ad",
                  "Resolved": "#1e8e3e", "Returned": "#1a73e8"}
OPEN_STATUSES = {"New", "Assigned", "Escalated", "Returned"}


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


# ---------------------------------------------------------------------------
# Look and feel (shared by every Dashboard B page)
# ---------------------------------------------------------------------------

PAGE_STYLE = """
* { box-sizing: border-box; }
body { margin: 0; font-family: Arial, sans-serif; background: #f0f2f5; color: #202124; }
a { color: #008069; text-decoration: none; }
a:hover { text-decoration: underline; }

/* Top bar: same green as Dashboard A */
.top-bar { background: #008069; color: white; padding: 12px 24px; display: flex;
           justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 8px; }
.top-bar h1 { margin: 0; font-size: 20px; }
.top-bar nav a { color: white; opacity: 0.85; margin-left: 18px; font-size: 14px; }
.top-bar nav a.active { opacity: 1; font-weight: bold; border-bottom: 2px solid white; padding-bottom: 3px; }
.top-bar nav a:hover { opacity: 1; text-decoration: none; }

.page { max-width: 1100px; margin: 24px auto; padding: 0 16px; }
.card { background: white; border-radius: 12px; box-shadow: 0 1px 3px rgba(0,0,0,0.12); }
h2 { font-size: 16px; margin: 0 0 12px; color: #3c4043; }

/* Summary boxes */
.stats { display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); gap: 12px; margin-bottom: 20px; }
.stat { padding: 16px; }
.stat .num { font-size: 30px; font-weight: bold; }
.stat .lbl { color: #5f6368; font-size: 13px; margin-top: 2px; }

/* Status badge */
.badge { display: inline-block; padding: 3px 10px; border-radius: 999px; color: white;
         font-size: 12px; font-weight: bold; }

/* Filter chips */
.chips { margin-bottom: 14px; }
.chip { display: inline-block; padding: 6px 14px; margin: 0 6px 6px 0; border-radius: 999px;
        background: white; border: 1px solid #dadce0; color: #3c4043; font-size: 13px; }
.chip.on { background: #008069; border-color: #008069; color: white; }
.chip:hover { text-decoration: none; border-color: #008069; }

/* Case table */
table { width: 100%; border-collapse: collapse; }
th { text-align: left; font-size: 12px; text-transform: uppercase; color: #5f6368;
     padding: 12px 16px; border-bottom: 1px solid #eee; }
td { padding: 10px 16px; border-bottom: 1px solid #f1f3f4; font-size: 14px; vertical-align: middle; }
tr.click { cursor: pointer; }
tr.click:hover td { background: #f8faf9; }
.thumb { width: 56px; height: 42px; object-fit: cover; border-radius: 6px; background: #eee; display: block; }
.muted { color: #80868b; }
.empty { padding: 40px; text-align: center; color: #5f6368; }

/* Case detail */
.back { display: inline-block; margin-bottom: 12px; font-size: 14px; }
.case-head { display: flex; align-items: center; gap: 12px; margin-bottom: 16px; flex-wrap: wrap; }
.case-head h1 { margin: 0; font-size: 22px; }
.grid { display: grid; grid-template-columns: 3fr 2fr; gap: 16px; }
@media (max-width: 800px) { .grid { grid-template-columns: 1fr; } }
.photos { display: grid; gap: 4px; grid-template-columns: 1fr; border-radius: 12px; overflow: hidden; }
.photos.two { grid-template-columns: 1fr 1fr; }
.photo { position: relative; }
.photo img { width: 100%; height: 340px; object-fit: cover; display: block; background: #eee; }
.photo span { position: absolute; top: 10px; left: 10px; background: rgba(0,0,0,0.65); color: white;
              font-size: 12px; font-weight: bold; padding: 4px 10px; border-radius: 999px; }
.details { padding: 20px; }
.field { padding: 10px 0; border-bottom: 1px solid #f1f3f4; }
.field:last-child { border-bottom: none; }
.field .k { font-size: 12px; color: #5f6368; text-transform: uppercase; }
.field .v { font-size: 15px; margin-top: 3px; }

/* Timeline */
.timeline { padding: 20px; margin-top: 16px; }
.step { display: flex; gap: 12px; align-items: flex-start; padding-bottom: 14px; }
.step .dot { width: 12px; height: 12px; border-radius: 50%; margin-top: 4px; flex-shrink: 0; }
.step .t { font-size: 14px; }
.step .d { font-size: 12px; color: #5f6368; }

/* Close form */
.close { padding: 20px; margin-top: 16px; }
.close label { display: block; font-size: 13px; color: #3c4043; margin: 14px 0 6px; font-weight: bold; }
.close input[type=file], .close select { width: 100%; padding: 10px; border: 1px solid #dadce0;
              border-radius: 8px; font-size: 14px; background: #fafafa; }
.btn { margin-top: 18px; width: 100%; background: #1e8e3e; color: white; border: none;
       padding: 12px; border-radius: 8px; font-size: 15px; font-weight: bold; cursor: pointer; }
.btn:hover { background: #188038; }
.done { padding: 16px 20px; margin-top: 16px; color: #1e8e3e; font-weight: bold; }

/* Monthly report bars */
.bars { padding: 20px; }
.bar-row { display: grid; grid-template-columns: 180px 1fr 40px; align-items: center; gap: 10px; margin: 8px 0; font-size: 14px; }
.bar-bg { background: #f1f3f4; border-radius: 6px; height: 14px; overflow: hidden; }
.bar { height: 100%; border-radius: 6px; background: #008069; }
.report-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(320px, 1fr)); gap: 16px; margin-bottom: 16px; }
.toolbar { display: flex; gap: 8px; align-items: center; margin-bottom: 16px; flex-wrap: wrap; }
.toolbar input, .toolbar button { padding: 8px 12px; border: 1px solid #dadce0; border-radius: 8px; font-size: 14px; background: white; cursor: pointer; }
.toolbar .primary { background: #008069; color: white; border-color: #008069; }
@media print {
  .top-bar, .toolbar, .back { display: none; }
  body { background: white; }
  .card { box-shadow: none; border: 1px solid #ddd; }
}
"""


def badge(status):
    colour = STATUS_COLOURS.get(status, "#5f6368")
    return f'<span class="badge" style="background:{colour}">{escape(status)}</span>'


def layout(title, active, body):
    """Wraps a page in the shared top bar and style."""
    def link(href, name, key):
        cls = "active" if key == active else ""
        return f'<a class="{cls}" href="{href}">{name}</a>'
    return f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{escape(title)} - WasteWise</title><style>{PAGE_STYLE}</style></head><body>
<header class="top-bar">
  <h1>WasteWise Desa Mentari</h1>
  <nav>{link("/dashboard/map", "Live map", "map")}{link("/dashboard-b/cases", "Cases", "cases")}{link("/dashboard/assisted-report", "Assisted Report", "assisted")}{link("/dashboard-b/reports/monthly", "Monthly report", "report")}</nav>
</header>
<main class="page">{body}</main></body></html>"""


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
def case_list(status: str = ""):
    reports = load_reports()
    open_count = sum(1 for r in reports if r.get("status", "New") in OPEN_STATUSES)
    resolved_count = sum(1 for r in reports if r.get("status") == "Resolved")

    # Status filter chips: All, New, Assigned, ...
    chips = f'<a class="chip {"on" if not status else ""}" href="/dashboard-b/cases">All ({len(reports)})</a>'
    for s in STATUS_COLOURS:
        n = sum(1 for r in reports if r.get("status", "New") == s)
        chips += f'<a class="chip {"on" if status == s else ""}" href="/dashboard-b/cases?status={s}">{s} ({n})</a>'

    shown = [r for r in reports if not status or r.get("status", "New") == status]
    rows = "".join(
        f"""<tr class="click" onclick="location.href='/dashboard-b/cases/{escape(r['report_id'])}'">
            <td><img class="thumb" src="/dashboard-b/photos/{escape(r['photo'])}" alt=""></td>
            <td><a href="/dashboard-b/cases/{escape(r['report_id'])}"><b>{escape(r['report_id'])}</b></a></td>
            <td>{nice_date(r.get('date'))}</td>
            <td>{escape(r.get('location', '-'))}</td>
            <td class="{'' if r.get('waste_type') else 'muted'}">{escape(r.get('waste_type', 'Not tagged yet'))}</td>
            <td>{badge(r.get('status', 'New'))}</td></tr>"""
        for r in shown
    )
    table = (f'<table><tr><th>Photo</th><th>Case</th><th>Reported</th><th>Location</th><th>Waste type</th><th>Status</th></tr>{rows}</table>'
             if shown else '<div class="empty">No cases here yet. Reports sent through the WhatsApp bot will appear here.</div>')

    body = f"""
    <div class="stats">
      <div class="card stat"><div class="num">{len(reports)}</div><div class="lbl">Total reports</div></div>
      <div class="card stat"><div class="num" style="color:#d93025">{open_count}</div><div class="lbl">Open cases</div></div>
      <div class="card stat"><div class="num" style="color:#1e8e3e">{resolved_count}</div><div class="lbl">Resolved</div></div>
    </div>
    <div class="chips">{chips}</div>
    <div class="card">{table}</div>"""
    return layout("Cases", "cases", body)


@router.get("/dashboard-b/cases/{report_id}", response_class=HTMLResponse)
def case_detail(report_id: str):
    r = load_report(report_id)
    if r is None:
        return HTMLResponse(layout("Case not found", "cases",
            '<a class="back" href="/dashboard-b/cases">&larr; All cases</a><div class="card empty">Case not found.</div>'),
            status_code=404)

    status = r.get("status", "New")
    waste_type = r.get("waste_type", "Not tagged yet")
    rid = escape(r["report_id"])

    # Photo history: before, plus after once closed
    photos = f'<div class="photo"><img src="/dashboard-b/photos/{escape(r["photo"])}" alt="Before"><span>Before</span></div>'
    if r.get("after_photo"):
        photos += f'<div class="photo"><img src="/dashboard-b/photos/{escape(r["after_photo"])}" alt="After"><span>After</span></div>'
    photo_cls = "photos two" if r.get("after_photo") else "photos"

    # Timeline of what happened to the case
    steps = f'<div class="step"><div class="dot" style="background:{STATUS_COLOURS["New"]}"></div><div><div class="t">Reported via WhatsApp</div><div class="d">{nice_date(r.get("date"))}</div></div></div>'
    if status == "Resolved":
        steps += f'<div class="step"><div class="dot" style="background:{STATUS_COLOURS["Resolved"]}"></div><div><div class="t">Resolved by JMB/MC with after-photo</div><div class="d">{nice_date(r.get("closed_at"))}</div></div></div>'
    else:
        steps += f'<div class="step"><div class="dot" style="background:#dadce0"></div><div><div class="t muted">Waiting to be cleared</div></div></div>'

    if status != "Resolved":
        options = "".join(f"<option {'selected' if t == waste_type else ''}>{t}</option>" for t in WASTE_TYPES)
        action = f"""
        <div class="card close"><h2>Close this case</h2>
          <form action="/dashboard-b/cases/{rid}/close" method="post" enctype="multipart/form-data">
            <label>After-photo (spot cleaned)</label>
            <input type="file" name="after_photo" accept="image/*" required>
            <label>Waste type (fix it if the label is wrong)</label>
            <select name="waste_type">{options}</select>
            <button class="btn" type="submit">Mark as Resolved</button>
          </form></div>"""
    else:
        action = '<div class="card done">&#10003; This case is resolved.</div>'

    body = f"""
    <a class="back" href="/dashboard-b/cases">&larr; All cases</a>
    <div class="case-head"><h1>Case {rid}</h1>{badge(status)}</div>
    <div class="grid">
      <div>
        <div class="card {photo_cls}">{photos}</div>
        <div class="card timeline"><h2>Timeline</h2>{steps}</div>
      </div>
      <div>
        <div class="card details">
          <div class="field"><div class="k">Location</div><div class="v">{escape(r.get('location', '-'))}</div></div>
          <div class="field"><div class="k">Waste type</div><div class="v">{escape(waste_type)}</div></div>
          <div class="field"><div class="k">Reported at</div><div class="v">{nice_date(r.get('date'))}</div></div>
          <div class="field"><div class="k">Status</div><div class="v">{badge(status)}</div></div>
        </div>
        {action}
      </div>
    </div>"""
    return layout(f"Case {r['report_id']}", "cases", body)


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

    def bar_chart(title, rows, colour_of=None):
        top = max([n for _, n in rows], default=1)
        lines = "".join(
            f'<div class="bar-row"><div>{escape(name)}</div><div class="bar-bg">'
            f'<div class="bar" style="width:{n / top * 100:.0f}%;background:{(colour_of or {}).get(name, "#008069")}"></div></div><div><b>{n}</b></div></div>'
            for name, n in rows
        ) or '<div class="muted">No data</div>'
        return f'<div class="card bars"><h2>{title}</h2>{lines}</div>'

    resolved = sum(1 for r in cases if r.get("status") == "Resolved")
    rate = f"{resolved / len(cases) * 100:.0f}%" if cases else "-"
    rows = "".join(
        f"<tr><td><b>{escape(r['report_id'])}</b></td><td>{nice_date(r.get('date'))}</td><td>{escape(r.get('location', '-'))}</td>"
        f"<td>{escape(r.get('waste_type', 'Not tagged yet'))}</td><td>{badge(r.get('status', 'New'))}</td></tr>"
        for r in sorted(cases, key=lambda r: r.get("date", ""))
    )
    table = (f"<table><tr><th>Case</th><th>Reported</th><th>Location</th><th>Waste type</th><th>Status</th></tr>{rows}</table>"
             if cases else '<div class="empty">No cases this month.</div>')

    body = f"""
    <form class="toolbar" method="get">
      <input type="month" name="month" value="{escape(month)}">
      <button type="submit">Show</button>
      <button type="button" class="primary" onclick="window.print()">Save as PDF</button>
    </form>
    <div class="card" style="padding:20px;margin-bottom:16px">
      <h1 style="margin:0;font-size:22px">Monthly Report: {escape(month)}</h1>
      <div class="muted" style="margin-top:4px">WasteWise Desa Mentari, for Majlis Bandaraya Petaling Jaya (MBPJ) and JMB/MC</div>
    </div>
    <div class="stats">
      <div class="card stat"><div class="num">{len(cases)}</div><div class="lbl">Total reports</div></div>
      <div class="card stat"><div class="num" style="color:#1e8e3e">{resolved}</div><div class="lbl">Resolved</div></div>
      <div class="card stat"><div class="num" style="color:#d93025">{len(cases) - resolved}</div><div class="lbl">Still open</div></div>
      <div class="card stat"><div class="num">{rate}</div><div class="lbl">Resolution rate</div></div>
    </div>
    <div class="report-grid">
      {bar_chart("Cases by location", count_by("location", "-"))}
      {bar_chart("Cases by waste type", count_by("waste_type", "Not tagged yet"))}
    </div>
    {bar_chart("Cases by status", count_by("status", "New"), STATUS_COLOURS)}
    <div class="card" style="margin-top:16px"><h2 style="padding:16px 16px 0">All cases</h2>{table}</div>
    <p class="muted" style="font-size:12px">Generated by WasteWise on {datetime.now().strftime("%Y-%m-%d %H:%M")}.</p>"""
    return layout(f"Monthly report {month}", "report", body)
