"""
Dashboard B routes: case list, case detail with photo history, JMB/MC actions,
closing flow and the monthly council report.

Owner: Dashboard B (Michael). Integration (tech lead): reads and writes the SQLite
database through core/cases.py instead of the bot's JSON files, and adds what the plan
asks the JMB/MC to do on a case: assign, escalate to the council, correct the label
and close with an after-photo. The list is sorted by health risk with filters
(Dashboard A's task, built here so there is one case list).

All routes are on one APIRouter, added to the main app in app.py.

URLs:
    /dashboard-b/cases                       case list (sorted by health risk, with filters)
    /dashboard-b/cases/{ref}                 case detail page + actions
    /dashboard-b/cases/{ref}/assign          POST: assign to a team
    /dashboard-b/cases/{ref}/escalate        POST: escalate to MBPJ
    /dashboard-b/cases/{ref}/label           POST: correct the waste type
    /dashboard-b/cases/{ref}/close           POST: after-photo + resolve
    /dashboard-b/api/cases/{ref}             the same case as JSON
    /dashboard-b/reports/monthly             monthly council report (Save as PDF)
    /dashboard-b/photos/{file}               serves report photos
"""

import os
from datetime import datetime, timedelta
from html import escape
from urllib.parse import urlencode

from fastapi import APIRouter, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse, HTMLResponse, RedirectResponse

from core import cases, config

router = APIRouter()

LABELS = cases.LABELS
TAG_NAMES = {label: cases.tag_name(label) for label in LABELS}

# Same colours as Dashboard A's map, so the whole dashboard looks like one system
STATUS_COLOURS = {"New": "#d93025", "Assigned": "#f29900", "Escalated": "#8e44ad",
                  "Returned": "#1a73e8", "Resolved": "#1e8e3e"}
RISK_COLOURS = {"High": "#d93025", "Medium": "#f29900", "Low": "#1e8e3e", "None": "#80868b", "Unknown": "#80868b"}
OPEN_STATUSES = cases.OPEN_STATUSES
SOURCE_LABELS = {"whatsapp": "WhatsApp", "fake": "WhatsApp (test page)", "assisted": "Assisted report",
                 "seed": "Demo data"}
EVENT_COLOURS = {"reported": STATUS_COLOURS["New"], "assigned": STATUS_COLOURS["Assigned"],
                 "escalated": STATUS_COLOURS["Escalated"], "returned": STATUS_COLOURS["Returned"],
                 "resolved": STATUS_COLOURS["Resolved"], "hotspot": "#d93025"}
NO_PHOTO = "/dashboard-a/static/no_photo.svg"


def nice_date(iso_text):
    """'2026-12-08T17:03:00' -> '2026-12-08 17:03'"""
    if not iso_text:
        return "-"
    return iso_text.replace("T", " ")[:16]


def photo_url(file_name):
    return f"/dashboard-b/photos/{escape(file_name)}" if file_name else NO_PHOTO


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

/* Added at integration: risk badges, filters, actions, notices */
.risk { display: inline-block; padding: 2px 9px; border-radius: 999px; border: 2px solid; font-size: 12px; font-weight: bold; background: white; }
.pill { display: inline-block; padding: 1px 8px; border-radius: 999px; font-size: 11px; background: #e6f4ea; color: #137333; margin-left: 4px; }
.pill.blue { background: #e8f0fe; color: #1a73e8; }
.pill.amber { background: #fef7e0; color: #b06000; }
.filters { display: flex; gap: 8px; flex-wrap: wrap; align-items: center; margin-bottom: 14px; }
.filters select { padding: 7px 10px; border: 1px solid #dadce0; border-radius: 8px; font-size: 13px; background: white; }
.filters .check { font-size: 13px; color: #3c4043; }
.hotspots { padding: 12px 16px; margin-bottom: 14px; border-left: 4px solid #d93025; font-size: 14px; }
.notice { padding: 12px 16px; margin-bottom: 14px; border-left: 4px solid #5f6368; font-size: 14px; }
.notice.blue { border-color: #1a73e8; }
.notice.amber { border-color: #f29900; }
.reasons { margin: 6px 0 0; padding-left: 18px; font-size: 13px; color: #3c4043; }
.small { font-size: 12px; }
.inline { display: flex; gap: 8px; margin-top: 8px; }
.inline input[type=text], .inline select { flex: 1; padding: 9px; border: 1px solid #dadce0; border-radius: 8px; font-size: 14px; }
.btn.small-btn { width: auto; margin-top: 0; padding: 9px 14px; font-size: 13px; white-space: nowrap; }
.btn.grey { background: #5f6368; } .btn.amber { background: #f29900; } .btn.purple { background: #8e44ad; }
"""


def badge(status):
    colour = STATUS_COLOURS.get(status, "#5f6368")
    return f'<span class="badge" style="background:{colour}">{escape(status)}</span>'


def risk_badge(case):
    if case["risk_score"] is None:
        return '<span class="muted">Not scored</span>'
    colour = RISK_COLOURS.get(case["risk_level"], "#5f6368")
    return (f'<span class="risk" style="border-color:{colour};color:{colour}">'
            f'{case["risk_score"]} {escape(case["risk_level"] or "")}</span>')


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


def error_page(message, status_code=400, back="/dashboard-b/cases"):
    body = f'<a class="back" href="{escape(back)}">&larr; Back</a><div class="card empty">{escape(message)}</div>'
    return HTMLResponse(layout("Problem", "cases", body), status_code=status_code)


# ---------------------------------------------------------------------------
# Pages
# ---------------------------------------------------------------------------

@router.get("/dashboard-b/photos/{file_name}")
def photo(file_name: str):
    path = os.path.join(config.PHOTO_DIR, os.path.basename(file_name))
    if not os.path.isfile(path):
        raise HTTPException(status_code=404)
    return FileResponse(path)


@router.get("/dashboard-b/api/cases/{ref}")
def case_data(ref: str):
    case = cases.get_case(ref)
    if case is None:
        raise HTTPException(status_code=404, detail="Case not found")
    return case


@router.get("/dashboard-b/cases", response_class=HTMLResponse)
def case_list(status: str = "", place: str = "", type: str = "", review: str = "", sort: str = "risk"):
    everything = cases.list_cases()
    shown = cases.list_cases(status=status or None, landmark_id=place or None, tag=type or None,
                             review_only=bool(review), sort=sort)
    open_count = sum(1 for c in everything if c["is_open"])
    high_count = sum(1 for c in everything if c["is_open"] and c["risk_level"] == "High")
    resolved_count = sum(1 for c in everything if c["status"] == "Resolved")
    check_count = sum(1 for c in everything if c["is_open"] and c["needs_check"])
    landmarks = cases.get_landmarks()
    names = {l["id"]: l["name"] for l in landmarks}
    hotspots = cases.current_hotspots()

    def url(**changes):
        params = {"status": status, "place": place, "type": type, "review": review, "sort": sort}
        params.update(changes)
        return "/dashboard-b/cases?" + urlencode({k: v for k, v in params.items() if v})

    # Status filter chips: All, New, Assigned, ...
    chips = f'<a class="chip {"on" if not status else ""}" href="{url(status="")}">All ({len(everything)})</a>'
    for s in STATUS_COLOURS:
        n = sum(1 for c in everything if c["status"] == s)
        chips += f'<a class="chip {"on" if status == s else ""}" href="{url(status=s)}">{s} ({n})</a>'

    place_options = "".join(
        f'<option value="{l["id"]}" {"selected" if str(l["id"]) == place else ""}>{l["number"]}. {escape(l["name"])}</option>'
        for l in landmarks)
    type_options = "".join(
        f'<option value="{t}" {"selected" if t == type else ""}>{TAG_NAMES[t]}</option>' for t in LABELS)
    type_options += f'<option value="untagged" {"selected" if type == "untagged" else ""}>Not tagged yet</option>'
    filters = f"""
    <form class="filters" method="get">
      <input type="hidden" name="status" value="{escape(status)}">
      <select name="place" onchange="this.form.submit()"><option value="">All places</option>{place_options}</select>
      <select name="type" onchange="this.form.submit()"><option value="">All waste types</option>{type_options}</select>
      <select name="sort" onchange="this.form.submit()">
        <option value="risk" {"selected" if sort != "newest" else ""}>Highest health risk first</option>
        <option value="newest" {"selected" if sort == "newest" else ""}>Newest first</option>
      </select>
      <label class="check"><input type="checkbox" name="review" value="1" {"checked" if review else ""}
             onchange="this.form.submit()"> Needs label check only</label>
    </form>"""

    hotspot_html = ""
    if hotspots:
        spots = " &middot; ".join(
            f'<a href="{url(place=str(lid))}"><b>{escape(names.get(lid, str(lid)))}</b></a> ({n} cases)'
            for lid, n in sorted(hotspots.items(), key=lambda item: -item[1]))
        hotspot_html = (f'<div class="card hotspots">&#128308; <b>Hotspots</b> (3+ cases in the last '
                        f'{config.HOTSPOT_WINDOW_DAYS} days): {spots}</div>')

    rows = ""
    for c in shown:
        ref = escape(c["ref"])
        extra = ""
        if c["duplicate_count"]:
            extra += f' <span class="pill">+{c["duplicate_count"]} report{"s" if c["duplicate_count"] > 1 else ""}</span>'
        if c["returned"]:
            extra += ' <span class="pill blue">Came back</span>'
        if c["needs_check"] and c["is_open"]:
            extra += ' <span class="pill amber">Check label</span>'
        rows += f"""<tr class="click" onclick="location.href='/dashboard-b/cases/{ref}'">
            <td><img class="thumb" src="{photo_url(c['photo'])}" alt=""></td>
            <td><a href="/dashboard-b/cases/{ref}"><b>{ref}</b></a>{extra}</td>
            <td>{nice_date(c['created_at'])}</td>
            <td>{escape(c['landmark_name'])}</td>
            <td class="{'' if c['tag'] else 'muted'}">{escape(c['tag_name'])}</td>
            <td>{risk_badge(c)}</td>
            <td>{badge(c['status'])}</td></tr>"""
    table = (f'<table><tr><th>Photo</th><th>Case</th><th>Reported</th><th>Location</th><th>Waste type</th>'
             f'<th>Health risk</th><th>Status</th></tr>{rows}</table>'
             if shown else '<div class="empty">No cases here yet. Reports sent through the WhatsApp bot will appear here.</div>')

    body = f"""
    <div class="stats">
      <div class="card stat"><div class="num">{len(everything)}</div><div class="lbl">Total cases</div></div>
      <div class="card stat"><div class="num" style="color:#d93025">{open_count}</div><div class="lbl">Open cases</div></div>
      <div class="card stat"><div class="num" style="color:#d93025">{high_count}</div><div class="lbl">Open, high risk</div></div>
      <div class="card stat"><div class="num" style="color:#f29900">{check_count}</div><div class="lbl">Need a label check</div></div>
      <div class="card stat"><div class="num" style="color:#1e8e3e">{resolved_count}</div><div class="lbl">Resolved</div></div>
    </div>
    {hotspot_html}
    <div class="chips">{chips}</div>
    {filters}
    <div class="card">{table}</div>
    <p class="muted small">Duplicate reports are merged into the first case (shown as "+1 report"). Open cases are sorted by
       health risk, so the ones most likely to harm residents come first.</p>"""
    return layout("Cases", "cases", body)


@router.get("/dashboard-b/cases/{ref}", response_class=HTMLResponse)
def case_detail(ref: str, msg: str = ""):
    r = cases.get_case(ref)
    if r is None:
        return error_page("Case not found.", 404)

    status = r["status"]
    rid = escape(r["ref"])
    landmark = r["landmark"]

    # Photo history: every 'before' photo (this report and its duplicates), then the after-photo
    photo_items = ""
    for p in r["photos"]:
        label = "After" if p["kind"] == "after" else ("Before" if p["case_id"] == r["id"] else f"Also reported ({escape(p['ref'])})")
        photo_items += (f'<div class="photo"><a href="{photo_url(p["file_name"])}" target="_blank">'
                        f'<img src="{photo_url(p["file_name"])}" alt="{label}"></a><span>{label}</span></div>')
    if not photo_items:
        photo_items = f'<div class="photo"><img src="{NO_PHOTO}" alt="No photo"><span>No photo</span></div>'
    photo_cls = "photos two" if len(r["photos"]) > 1 else "photos"

    # Timeline of what happened to the case
    steps = ""
    for e in r["events"]:
        colour = EVENT_COLOURS.get(e["action"], "#9aa0a6")
        steps += (f'<div class="step"><div class="dot" style="background:{colour}"></div><div>'
                  f'<div class="t">{escape(e["detail"] or e["action"])}</div><div class="d">{nice_date(e["at"])}</div></div></div>')
    if status != "Resolved" and not r["duplicate_of"]:
        steps += '<div class="step"><div class="dot" style="background:#dadce0"></div><div><div class="t muted">Waiting to be cleared</div></div></div>'

    # AI tag and risk details
    ai = "-"
    if r["ai_tag"] == "error":
        ai = f'<span class="muted">Tagging failed: {escape(r["ai_reason"] or "")}</span>'
    elif r["ai_tag"]:
        ai = (f'{escape(cases.tag_name(r["ai_tag"]))} <span class="muted">({(r["ai_confidence"] or 0):.0%} sure)</span>'
              f'<div class="muted small">{escape(r["ai_reason"] or "")}</div>')
    elif r["photo"] and cases.ai_available():
        ai = '<span class="muted">Tagging... refresh in a few seconds</span>'
    reasons = "".join(f"<li>{escape(x)}</li>" for x in r["risk_reasons"])
    risk_html = risk_badge(r) + (f'<ul class="reasons">{reasons}</ul>' if reasons else "")

    notice = ""
    if r["duplicate_of"]:
        notice = (f'<div class="card notice">This report was merged into <a href="/dashboard-b/cases/{escape(r["duplicate_of_ref"])}">'
                  f'<b>{escape(r["duplicate_of_ref"])}</b></a>: {escape(r["duplicate_reason"] or "")}. Update that case instead.</div>')
    elif r["returned"] and r["previous_case_ref"]:
        notice = (f'<div class="card notice blue">The rubbish came back within 14 days of '
                  f'<a href="/dashboard-b/cases/{escape(r["previous_case_ref"])}">{escape(r["previous_case_ref"])}</a> '
                  f'being cleared. This spot may need more than another cleanup.</div>')
    if r["needs_check"] and r["is_open"] and not r["duplicate_of"]:
        notice += '<div class="card notice amber">Please check the waste type below: the AI was unsure or could not tag this photo.</div>'
    if msg:
        notice = f'<div class="card notice amber">{escape(msg)}</div>' + notice

    label_options = "".join(f"<option value='{t}' {'selected' if t == r['tag'] else ''}>{TAG_NAMES[t]}</option>"
                            for t in LABELS)
    if r["duplicate_of"]:
        action = ""
    elif status == "Resolved":
        closed_text = ("Closed as not a rubbish problem" if r["tag"] == "not_rubbish"
                       else "Resolved. Everyone who reported it has been sent the closing message")
        action = f'<div class="card done">&#10003; {closed_text} ({nice_date(r["resolved_at"])}).</div>'
    else:
        action = f"""
        <div class="card close"><h2>Correct the waste type</h2>
          <form action="/dashboard-b/cases/{rid}/label" method="post" class="inline">
            <select name="label">{label_options}</select>
            <button class="btn small-btn grey" type="submit">Save label</button>
          </form>
          <p class="muted small">The health risk score is worked out again with the new label.</p>
        </div>
        <div class="card close"><h2>Assign or escalate</h2>
          <form action="/dashboard-b/cases/{rid}/assign" method="post" class="inline">
            <input type="text" name="team" maxlength="80" placeholder="e.g. Cleaning contractor" value="{escape(r['assigned_to'] or '')}" required>
            <button class="btn small-btn amber" type="submit">Assign</button>
          </form>
          <form action="/dashboard-b/cases/{rid}/escalate" method="post" class="inline">
            <input type="text" name="note" maxlength="300" placeholder="Note for MBPJ (optional)">
            <button class="btn small-btn purple" type="submit">Escalate to MBPJ</button>
          </form>
          <p class="muted small">{escape(landmark['name'])} is cleaned by <b>{escape(landmark['owner'])}</b>.
             Escalate when the council (roads, public drains, open land) needs to act.</p>
        </div>
        <div class="card close"><h2>Close this case</h2>
          <form action="/dashboard-b/cases/{rid}/close" method="post" enctype="multipart/form-data">
            <label>After-photo (spot cleaned){" - not needed for a photo that isn't rubbish" if r["tag"] == "not_rubbish" else ""}</label>
            <input type="file" name="after_photo" accept="image/jpeg,image/png,image/webp" {"" if r["tag"] == "not_rubbish" else "required"}>
            <label>Waste type (fix it if the label is wrong)</label>
            <select name="waste_type">{label_options}</select>
            <button class="btn" type="submit">Mark as Resolved</button>
          </form></div>"""

    duplicates = ""
    if r["duplicates"]:
        duplicates = '<div class="field"><div class="k">Also reported by</div><div class="v">' + ", ".join(
            f'<a href="/dashboard-b/cases/{escape(d["ref"])}">{escape(d["ref"])}</a>' for d in r["duplicates"]) + "</div></div>"

    body = f"""
    <a class="back" href="/dashboard-b/cases">&larr; All cases</a>
    <div class="case-head"><h1>Case {rid}</h1>{badge(status)}</div>
    {notice}
    <div class="grid">
      <div>
        <div class="card {photo_cls}">{photo_items}</div>
        <div class="card timeline"><h2>Timeline</h2>{steps}</div>
      </div>
      <div>
        <div class="card details">
          <div class="field"><div class="k">Location</div><div class="v">{landmark['number']}. {escape(landmark['name'])}
               <div class="muted small">Cleaned by {escape(landmark['owner'])}{" &middot; next to a drain" if landmark['near_drain'] else ""}</div></div></div>
          <div class="field"><div class="k">Waste type</div><div class="v">{escape(r['tag_name'])}
               {'<span class="muted small">(set by JMB/MC)</span>' if r['final_tag'] else ''}</div></div>
          <div class="field"><div class="k">Health risk</div><div class="v">{risk_html}</div></div>
          <div class="field"><div class="k">AI tag</div><div class="v">{ai}</div></div>
          {f'<div class="field"><div class="k">Description</div><div class="v">{escape(r["description"])}</div></div>' if r['description'] else ''}
          <div class="field"><div class="k">Reported</div><div class="v">{nice_date(r['created_at'])} via {SOURCE_LABELS.get(r['source'], r['source'])}</div></div>
          {f'<div class="field"><div class="k">Assigned to</div><div class="v">{escape(r["assigned_to"])}</div></div>' if r['assigned_to'] else ''}
          {f'<div class="field"><div class="k">Escalation note</div><div class="v">{escape(r["escalation_note"])}</div></div>' if r['escalation_note'] else ''}
          {duplicates}
          <div class="field"><div class="k">Status</div><div class="v">{badge(status)}</div></div>
        </div>
        {action}
      </div>
    </div>"""
    return layout(f"Case {r['ref']}", "cases", body)


def _back_to(ref, error=None):
    target = f"/dashboard-b/cases/{ref}"
    if error:
        target += "?" + urlencode({"msg": error})
    return RedirectResponse(target, status_code=303)


def _run_action(ref, action, *args):
    try:
        action(ref, *args)
    except LookupError:
        raise HTTPException(status_code=404, detail="Case not found")
    except ValueError as e:
        return _back_to(ref, str(e))
    return _back_to(ref)


@router.post("/dashboard-b/cases/{ref}/assign")
def assign_case(ref: str, team: str = Form("")):
    return _run_action(ref, cases.assign, team)


@router.post("/dashboard-b/cases/{ref}/escalate")
def escalate_case(ref: str, note: str = Form("")):
    return _run_action(ref, cases.escalate, note)


@router.post("/dashboard-b/cases/{ref}/label")
def label_case(ref: str, label: str = Form(...)):
    return _run_action(ref, cases.relabel, label)


@router.post("/dashboard-b/cases/{ref}/close")
def close_case(ref: str, after_photo: UploadFile | None = File(None), waste_type: str = Form("")):
    data = after_photo.file.read(config.MAX_PHOTO_BYTES + 1) if after_photo is not None and after_photo.filename else None
    label = waste_type if waste_type in LABELS else None
    return _run_action(ref, cases.resolve, data, label)


# ---------------------------------------------------------------------------
# Monthly council report
# ---------------------------------------------------------------------------

@router.get("/dashboard-b/reports/monthly", response_class=HTMLResponse)
def monthly_report(month: str = ""):
    if not month:
        month = config.now().strftime("%Y-%m")
    month_cases = cases.list_cases(month=month, sort="newest")
    month_cases.sort(key=lambda c: c["created_at"])

    def count_by(key, default):
        counts = {}
        for c in month_cases:
            value = c.get(key) or default
            counts[value] = counts.get(value, 0) + 1
        return sorted(counts.items(), key=lambda item: item[1], reverse=True)

    def bar_chart(title, rows, colour_of=None):
        top = max([n for _, n in rows], default=1)
        lines = "".join(
            f'<div class="bar-row"><div>{escape(str(name))}</div><div class="bar-bg">'
            f'<div class="bar" style="width:{n / top * 100:.0f}%;background:{(colour_of or {}).get(name, "#008069")}"></div></div><div><b>{n}</b></div></div>'
            for name, n in rows
        ) or '<div class="muted">No data</div>'
        return f'<div class="card bars"><h2>{title}</h2>{lines}</div>'

    total = len(month_cases)
    resolved = [c for c in month_cases if c["status"] == "Resolved"]
    rate = f"{len(resolved) / total * 100:.0f}%" if total else "-"
    hours = [h for h in (cases.hours_to_clear(c) for c in resolved) if h is not None]
    avg_clear = (f"{sum(hours) / len(hours) / 24:.1f} days" if sum(hours) / len(hours) >= 48
                 else f"{sum(hours) / len(hours):.0f} hours") if hours else "-"
    returned = sum(1 for c in month_cases if c["returned"])
    recurrence = f"{returned / total * 100:.0f}%" if total else "-"
    try:
        first_day = datetime.strptime(month + "-01", "%Y-%m-%d")
    except ValueError:
        return error_page("Month must look like 2026-12.", 400, "/dashboard-b/reports/monthly")
    next_month = (first_day + timedelta(days=32)).replace(day=1)
    days = (min(next_month, config.now() + timedelta(days=1)) - first_day).days if first_day <= config.now() else 0
    per_week = f"{total / max(days, 1) * 7:.1f}" if days else "-"
    merged = sum(c["duplicate_count"] for c in month_cases)
    escalated = [c for c in month_cases if c["status"] == "Escalated"]
    council = [c for c in month_cases if c["landmark"]["owner"] == "MBPJ"]

    rows = "".join(
        f"<tr><td><b>{escape(c['ref'])}</b></td><td>{nice_date(c['created_at'])}</td><td>{escape(c['landmark_name'])}</td>"
        f"<td>{escape(c['tag_name'])}</td><td>{risk_badge(c)}</td><td>{badge(c['status'])}</td></tr>"
        for c in month_cases
    )
    table = (f"<table><tr><th>Case</th><th>Reported</th><th>Location</th><th>Waste type</th><th>Risk</th><th>Status</th></tr>{rows}</table>"
             if month_cases else '<div class="empty">No cases this month.</div>')
    escalated_rows = "".join(
        f"<tr><td><b>{escape(c['ref'])}</b></td><td>{escape(c['landmark_name'])}</td><td>{escape(c['tag_name'])}</td>"
        f"<td>{escape(c['escalation_note'] or '-')}</td></tr>" for c in escalated)
    escalated_html = (f'<div class="card" style="margin-top:16px"><h2 style="padding:16px 16px 0">For MBPJ: escalated cases</h2>'
                      f'<table><tr><th>Case</th><th>Location</th><th>Waste type</th><th>Note</th></tr>{escalated_rows}</table></div>'
                      if escalated else "")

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
      <div class="card stat"><div class="num">{total}</div><div class="lbl">Cases (after merging {merged} duplicate report{"s" if merged != 1 else ""})</div></div>
      <div class="card stat"><div class="num" style="color:#1e8e3e">{len(resolved)}</div><div class="lbl">Resolved ({rate})</div></div>
      <div class="card stat"><div class="num">{avg_clear}</div><div class="lbl">Average time to clear</div></div>
      <div class="card stat"><div class="num" style="color:#1a73e8">{recurrence}</div><div class="lbl">Came back within 14 days</div></div>
      <div class="card stat"><div class="num">{per_week}</div><div class="lbl">Reports per week</div></div>
      <div class="card stat"><div class="num" style="color:#8e44ad">{len(council)}</div><div class="lbl">At council (MBPJ) areas</div></div>
    </div>
    <div class="report-grid">
      {bar_chart("Cases by location", count_by("landmark_name", "-"))}
      {bar_chart("Cases by waste type", count_by("tag_name", "Not tagged yet"))}
    </div>
    <div class="report-grid">
      {bar_chart("Cases by status", count_by("status", "New"), STATUS_COLOURS)}
      {bar_chart("Cases by health risk", count_by("risk_level", "Unknown"), RISK_COLOURS)}
    </div>
    {escalated_html}
    <div class="card" style="margin-top:16px"><h2 style="padding:16px 16px 0">All cases</h2>{table}</div>
    <p class="muted" style="font-size:12px">Generated by WasteWise on {config.now().strftime("%Y-%m-%d %H:%M")}.
       Prototype: no names or phone numbers are stored. Health risk weights: see ai_evaluation/risk.py.</p>"""
    return layout(f"Monthly report {month}", "report", body)
