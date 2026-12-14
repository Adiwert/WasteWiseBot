"""
Dashboard B routes: case list, case page with photo history and the case's journey,
JMB/MC actions, closing flow and the monthly council report.

Owner: Dashboard B (Michael). Integration (tech lead): reads and writes the SQLite
database through core/cases.py, adds the JMB/MC actions from the plan (assign,
escalate to the council, correct the label, close with an after-photo), sorts the
list by health risk with filters, and uses the shared WasteWiseBot look
(/static/theme.css and /static/dashboard.css).

All routes are on one APIRouter, added to the main app in app.py.

URLs:
    /dashboard-b/cases                       case list (sorted by health risk, with filters)
    /dashboard-b/cases/{ref}                 case page + actions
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

from core import cases, config, journey

router = APIRouter()

LABELS = cases.LABELS
TAG_NAMES = {label: cases.tag_name(label) for label in LABELS}
STATUSES = ["New", "Assigned", "Escalated", "Returned", "Resolved"]
OPEN_STATUSES = cases.OPEN_STATUSES
LEVEL_COLOURS = {"High": "var(--alarm)", "Medium": "var(--amber)", "Low": "var(--sign)",
                 "None": "var(--ink-2)", "Unknown": "var(--rule)"}
STATUS_COLOURS = {"New": "var(--alarm)", "Assigned": "var(--bin)", "Escalated": "var(--ink)",
                  "Returned": "var(--hazard)", "Resolved": "var(--sign)"}
SOURCE_WORDS = {"whatsapp": "on WhatsApp", "fake": "on WhatsApp (demo phone)",
                "assisted": "through an assisted report", "seed": "on WhatsApp (demo data)"}
OWNER_WORDS = {"JMB/MC": "the JMB/MC", "MBPJ": "MBPJ (council)"}
NO_PHOTO = "/dashboard-a/static/no_photo.svg"


def nice_date(iso_text):
    """'2026-12-08T17:03:00' -> '8 Dec, 17:03'"""
    if not iso_text:
        return "-"
    moment = datetime.fromisoformat(iso_text)
    return f"{moment.day} {moment.strftime('%b')}, {moment.strftime('%H:%M')}"


def photo_url(file_name):
    return f"/dashboard-b/photos/{escape(file_name)}" if file_name else NO_PHOTO


# ---------------------------------------------------------------------------
# Shared pieces
# ---------------------------------------------------------------------------

def tag(status, text=None):
    return f'<span class="tag tag-{escape(status)}">{escape(text or status)}</span>'


def meter(case):
    score, level = case["risk_score"], case["risk_level"] or "None"
    filled = 0 if score is None else round(score / 10)
    cells = "".join(f'<i class="{"on" if i < filled else ""}"></i>' for i in range(10))
    label = "Health risk not scored yet" if score is None else f"Health risk {score} of 100, {level}"
    return f'<span class="meter" data-level="{escape(level)}" role="img" aria-label="{label}">{cells}</span>'


def risk_cell(case):
    if case["risk_score"] is None:
        return '<span class="muted small">Not scored</span>'
    return f'<span class="risk">{meter(case)}<b>{case["risk_score"]}</b></span>'


def topbar(active):
    links = [("/demo", "Live demo", "demo"), ("/dashboard/map", "Map", "map"), ("/dashboard-b/cases", "Cases", "cases"),
             ("/dashboard/assisted-report", "Assisted report", "assisted"),
             ("/dashboard-b/reports/monthly", "Monthly report", "report")]
    nav = "".join(f'<a href="{href}"{" aria-current=page" if key == active else ""}>{name}</a>'
                  for href, name, key in links)
    return f"""<header class="topbar">
  <a class="sign" href="/demo"><span class="sign-name">WasteWiseBot</span><span class="sign-place">Desa Mentari, Petaling Jaya</span></a>
  <nav class="nav" aria-label="Pages">{nav}</nav>
  <div class="topbar-end"><span class="plate" title="Phones, messages and the photo check are simulated">Prototype</span></div>
</header>"""


def layout(title, active, body):
    """Wraps a page in the shared top bar and look."""
    return f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{escape(title)} - WasteWiseBot</title>
<link rel="icon" href="/static/favicon.svg">
<link rel="stylesheet" href="/static/theme.css?v=4"><link rel="stylesheet" href="/static/dashboard.css?v=1">
</head><body>{topbar(active)}<main class="page">{body}</main></body></html>"""


def error_page(message, status_code=400, back="/dashboard-b/cases"):
    body = f'<a class="back" href="{escape(back)}">Back</a><div class="panel panel-pad"><p>{escape(message)}</p></div>'
    return HTMLResponse(layout("Problem", "cases", body), status_code=status_code)


def render_journey(case):
    """The same strip map as the live demo, drawn on the server."""
    steps = journey.build(case)["steps"]
    furthest = max((i for i, s in enumerate(steps) if s["state"] in ("done", "stop")), default=-1)
    items = ""
    for i, step in enumerate(steps):
        classes = ["done stop-here" if step["state"] == "stop" else step["state"]]
        if i < furthest:
            classes.append("through")
        notes = "".join(f"<li>{escape(n)}</li>" for n in step["notes"] if n)
        detail = step["detail"] or ("Not yet" if step["state"] == "waiting" else "")
        items += (f'<li class="{" ".join(classes)}"><span class="stop" aria-hidden="true"></span>'
                  f'<div class="what"><h3>{escape(step["title"])}</h3><p class="detail">{escape(detail)}</p>'
                  f'{f"<ul class=notes>{notes}</ul>" if notes else ""}</div>'
                  f'<span class="when">{escape(step["time"])}</span></li>')
    return f'<ol class="journey">{items}</ol>'


# ---------------------------------------------------------------------------
# Photos and JSON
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


# ---------------------------------------------------------------------------
# Case list
# ---------------------------------------------------------------------------

@router.get("/dashboard-b/cases", response_class=HTMLResponse)
def case_list(status: str = "", place: str = "", type: str = "", review: str = "", sort: str = "risk"):
    everything = cases.list_cases()
    shown = cases.list_cases(status=status or None, landmark_id=place or None, tag=type or None,
                             review_only=bool(review), sort=sort)
    open_cases = [c for c in everything if c["is_open"]]
    high = sum(1 for c in open_cases if c["risk_level"] == "High")
    checks = sum(1 for c in open_cases if c["needs_check"])
    landmarks = cases.get_landmarks()
    names = {l["id"]: l["name"] for l in landmarks}
    hotspots = cases.current_hotspots()

    def url(**changes):
        params = {"status": status, "place": place, "type": type, "review": review, "sort": sort}
        params.update(changes)
        query = urlencode({k: v for k, v in params.items() if v})
        return "/dashboard-b/cases" + ("?" + query if query else "")

    summary = f"{len(open_cases)} open case{'s' if len(open_cases) != 1 else ''}"
    summary += f", {high} at high health risk" if high else ""
    summary += f". {checks} need{'s' if checks == 1 else ''} the waste type checked." if checks else "."

    tapes = "".join(
        f'<p class="tape"><a href="{url(place=str(lid), status="")}"><b>{escape(names.get(lid, str(lid)))}</b></a> is a hotspot: '
        f'{n} cases in the last {config.HOTSPOT_WINDOW_DAYS} days.</p>'
        for lid, n in sorted(hotspots.items(), key=lambda item: -item[1]))

    tabs = f'<a href="{url(status="")}"{" aria-current=page" if not status else ""}>All <span>{len(everything)}</span></a>'
    for s in STATUSES:
        n = sum(1 for c in everything if c["status"] == s)
        tabs += (f'<a href="{url(status=s)}" style="--mark:{STATUS_COLOURS[s]}"{" aria-current=page" if status == s else ""}>'
                 f'{s} <span>{n}</span></a>')

    place_options = "".join(
        f'<option value="{l["id"]}" {"selected" if str(l["id"]) == place else ""}>{l["number"]}. {escape(l["name"])}</option>'
        for l in landmarks)
    type_options = "".join(f'<option value="{t}" {"selected" if t == type else ""}>{TAG_NAMES[t]}</option>' for t in LABELS)
    type_options += f'<option value="untagged" {"selected" if type == "untagged" else ""}>Not tagged yet</option>'

    rows = ""
    for c in shown:
        ref = escape(c["ref"])
        flags = ""
        if c["duplicate_count"]:
            flags += f'<span class="flag flag-merged">+{c["duplicate_count"]} report{"s" if c["duplicate_count"] > 1 else ""}</span>'
        if c["returned"]:
            flags += '<span class="flag flag-back">Came back</span>'
        if c["needs_check"] and c["is_open"]:
            flags += '<span class="flag flag-check">Check type</span>'
        owner = OWNER_WORDS.get(c["landmark"]["owner"], c["landmark"]["owner"])
        rows += f"""<tr class="row-link{'' if c['is_open'] else ' closed'}" data-level="{escape(c['risk_level'] or 'None')}"
              onclick="location.href='/dashboard-b/cases/{ref}'">
            <td><img class="thumb" src="{photo_url(c['photo'])}" alt=""></td>
            <td><a class="ref" href="/dashboard-b/cases/{ref}">{ref}</a>{flags}</td>
            <td><b>{escape(c['landmark_name'])}</b><br><span class="muted small">Cleaned by {escape(owner)}</span></td>
            <td class="{'' if c['tag'] else 'muted'}">{escape(c['tag_name'])}</td>
            <td>{risk_cell(c)}</td>
            <td>{tag(c['status'])}</td>
            <td class="muted small">{nice_date(c['created_at'])}</td></tr>"""
    if shown:
        table = (f'<table class="cases"><thead><tr><th><span class="visually-hidden">Photo</span></th><th>Case</th><th>Place</th>'
                 f'<th>Waste type</th><th>Health risk</th><th>Status</th><th>Reported</th></tr></thead><tbody>{rows}</tbody></table>')
    elif everything:
        table = '<div class="panel panel-pad"><p>No cases match these filters. <a href="/dashboard-b/cases">Show every case</a></p></div>'
    else:
        table = ('<div class="panel panel-pad"><p>No reports yet. Send one from the resident\'s phone on the '
                 '<a href="/demo">live demo</a>, or use the <a href="/dashboard/assisted-report">assisted report</a> form.</p></div>')

    body = f"""
    <div class="page-head">
      <div><h1>Cases</h1><p>{summary} Open cases are listed with the highest health risk first.</p></div>
    </div>
    {f'<div class="tapes">{tapes}</div>' if tapes else ''}
    <nav class="tabs" aria-label="Filter by status">{tabs}</nav>
    <form class="filters" method="get">
      <input type="hidden" name="status" value="{escape(status)}">
      <select name="place" aria-label="Place" onchange="this.form.submit()"><option value="">Every place</option>{place_options}</select>
      <select name="type" aria-label="Waste type" onchange="this.form.submit()"><option value="">Every waste type</option>{type_options}</select>
      <select name="sort" aria-label="Order" onchange="this.form.submit()">
        <option value="risk" {"selected" if sort != "newest" else ""}>Highest health risk first</option>
        <option value="newest" {"selected" if sort == "newest" else ""}>Newest first</option>
      </select>
      <label class="check"><input type="checkbox" name="review" value="1" {"checked" if review else ""}
             onchange="this.form.submit()"> Only cases whose waste type needs checking</label>
      <noscript><button class="btn btn-line" type="submit">Apply</button></noscript>
    </form>
    {table}
    <p class="muted small footnote">Reports of the same rubbish are merged into the first case and counted as "+1 report".</p>"""
    return layout("Cases", "cases", body)


# ---------------------------------------------------------------------------
# Case page
# ---------------------------------------------------------------------------

@router.get("/dashboard-b/cases/{ref}", response_class=HTMLResponse)
def case_detail(ref: str, msg: str = ""):
    r = cases.get_case(ref)
    if r is None:
        return error_page("There is no case with that number.", 404)

    status = r["status"]
    rid = escape(r["ref"])
    landmark = r["landmark"]
    owner = OWNER_WORDS.get(landmark["owner"], landmark["owner"])
    merged = bool(r["duplicate_of"])

    # Photos: this report's before-photo, the after-photo, then other residents' photos of the same rubbish
    before = [p for p in r["photos"] if p["kind"] == "before" and p["case_id"] == r["id"]]
    after = [p for p in r["photos"] if p["kind"] == "after"]
    others = [p for p in r["photos"] if p["kind"] == "before" and p["case_id"] != r["id"]]
    main = before[:1] + after[:1]
    figures = "".join(
        f'<figure><a href="{photo_url(p["file_name"])}" target="_blank"><img src="{photo_url(p["file_name"])}" '
        f'alt="{"After" if p["kind"] == "after" else "Before"} photo"></a>'
        f'<figcaption>{"After" if p["kind"] == "after" else "Before"}</figcaption></figure>' for p in main)
    if not figures:
        figures = f'<figure><img src="{NO_PHOTO}" alt="No photo"><figcaption>No photo with this report</figcaption></figure>'
    extra_photos = ""
    if others:
        extra_photos = '<div class="also"><h3>Also reported by other residents</h3><div class="also-row">' + "".join(
            f'<a href="/dashboard-b/cases/{escape(p["ref"])}"><img src="{photo_url(p["file_name"])}" alt="Photo from {escape(p["ref"])}">'
            f'<span>{escape(p["ref"])}</span></a>' for p in others) + "</div></div>"

    notices = ""
    if msg:
        notices += f'<p class="notice notice-warn" role="alert">{escape(msg)}</p>'
    if merged:
        notices += (f'<p class="notice">This report shows the same rubbish as <a href="/dashboard-b/cases/{escape(r["duplicate_of_ref"])}">'
                    f'<b>{escape(r["duplicate_of_ref"])}</b></a>, so it was added to that case. Work on that case instead.</p>')
    elif r["returned"] and r["previous_case_ref"]:
        notices += (f'<p class="notice notice-blue">The rubbish came back within 14 days of '
                    f'<a href="/dashboard-b/cases/{escape(r["previous_case_ref"])}">{escape(r["previous_case_ref"])}</a> being cleared. '
                    f'This spot may need a bin, a sign or council action rather than another cleanup.</p>')
    if r["needs_check"] and r["is_open"] and not merged:
        notices += '<p class="notice notice-warn">Please check the waste type: the photo check was unsure, failed, or there was no photo.</p>'

    # Health risk
    if merged:
        risk_html = f'<p class="muted">Scored on <a href="/dashboard-b/cases/{escape(r["duplicate_of_ref"])}">{escape(r["duplicate_of_ref"])}</a>, the case this report was added to.</p>'
    elif r["risk_score"] is None:
        risk_html = '<p class="muted">Not scored yet. Set the waste type and the score is worked out.</p>'
    else:
        reasons = "".join(f"<li>{escape(x)}</li>" for x in r["risk_reasons"])
        risk_html = (f'<p class="score" style="--level:{LEVEL_COLOURS.get(r["risk_level"], "var(--ink)")}"><b>{r["risk_score"]}</b>'
                     f'<span>of 100<br>{escape((r["risk_level"] or "").lower())} risk</span></p>{meter(r)}'
                     f'<ul class="reasons">{reasons}</ul>')

    # Photo check
    if r["ai_tag"] == "error":
        check = f'<p>The check failed: {escape(r["ai_reason"] or "")}</p>'
    elif r["ai_tag"]:
        reason = (r["ai_reason"] or "").replace("Simulated: ", "")
        check = (f'<p><b>{escape(cases.tag_name(r["ai_tag"]))}</b>, {(r["ai_confidence"] or 0):.0%} sure</p>'
                 f'<p class="muted small">{escape(reason)}</p>')
        if r["ai_model"] == "simulated":
            check += '<p class="muted small">Simulated check: the prototype does not call a real AI.</p>'
    elif r["photo"] and cases.ai_available():
        check = '<p class="muted">Checking the photo. Refresh in a few seconds.</p>'
    else:
        check = '<p class="muted">No photo check for this report.</p>'
    if r["final_tag"]:
        check += f'<p class="small">Waste type set by the JMB/MC: <b>{escape(r["tag_name"])}</b></p>'

    label_options = "".join(f"<option value='{t}' {'selected' if t == r['tag'] else ''}>{TAG_NAMES[t]}</option>"
                            for t in LABELS)
    if merged:
        actions = ""
    elif status == "Resolved":
        closed = ("Closed: the photo didn't show a rubbish problem." if r["tag"] == "not_rubbish"
                  else "Cleared. Everyone who reported it was sent the closing message.")
        actions = f'<section class="panel panel-pad done-panel"><h2>Resolved</h2><p>{closed}</p><p class="muted small">{nice_date(r["resolved_at"])}</p></section>'
    else:
        photo_needed = r["tag"] != "not_rubbish"
        if config.PUBLIC_DEMO:
            photo_field = '<p class="small">The public demo uses a stand-in after-photo.</p>'
        else:
            photo_field = (f'<div><label for="after">After-photo of the cleaned spot{"" if photo_needed else " (not needed: not rubbish)"}</label>'
                           f'<input id="after" type="file" name="after_photo" accept="image/jpeg,image/png,image/webp" {"required" if photo_needed else ""}></div>')
        actions = f"""
        <section class="panel panel-pad actions-panel">
          <h2>Clear this case</h2>
          <form action="/dashboard-b/cases/{rid}/close" method="post" enctype="multipart/form-data" class="stack">
            {photo_field}
            <div><label for="close-type">Waste type</label><select id="close-type" name="waste_type">{label_options}</select></div>
            <button class="btn btn-wide" type="submit">Mark as resolved</button>
          </form>
          <p class="muted small">Every resident who reported it gets a WhatsApp message saying it was cleared.</p>
        </section>
        <section class="panel panel-pad actions-panel">
          <h2>Hand it on</h2>
          <form action="/dashboard-b/cases/{rid}/assign" method="post" class="inline">
            <input type="text" name="team" maxlength="80" aria-label="Who will clear it" placeholder="Cleaning contractor"
                   value="{escape(r['assigned_to'] or '')}" required>
            <button class="btn btn-blue" type="submit">Assign</button>
          </form>
          <form action="/dashboard-b/cases/{rid}/escalate" method="post" class="inline">
            <input type="text" name="note" maxlength="300" aria-label="Note for MBPJ" placeholder="Note for MBPJ (optional)">
            <button class="btn btn-ink" type="submit">Escalate to MBPJ</button>
          </form>
          <p class="muted small">{escape(landmark['name'])} is cleaned by {escape(owner)}. Escalate when the council has to act
             (roads, public drains, open land).</p>
        </section>
        <section class="panel panel-pad actions-panel">
          <h2>Correct the waste type</h2>
          <form action="/dashboard-b/cases/{rid}/label" method="post" class="inline">
            <select name="label" aria-label="Waste type">{label_options}</select>
            <button class="btn btn-line" type="submit">Save</button>
          </form>
          <p class="muted small">The health risk is scored again with the new type.</p>
        </section>"""

    facts = ""
    if r["assigned_to"]:
        facts += f"<div><dt>Assigned to</dt><dd>{escape(r['assigned_to'])}</dd></div>"
    if r["escalation_note"]:
        facts += f"<div><dt>Note for MBPJ</dt><dd>{escape(r['escalation_note'])}</dd></div>"
    if r["description"]:
        facts += f"<div><dt>What was reported</dt><dd>{escape(r['description'])}</dd></div>"
    if r["duplicates"]:
        facts += "<div><dt>Also reported as</dt><dd>" + ", ".join(
            f'<a href="/dashboard-b/cases/{escape(d["ref"])}">{escape(d["ref"])}</a>' for d in r["duplicates"]) + "</dd></div>"

    body = f"""
    <a class="back" href="/dashboard-b/cases">All cases</a>
    <div class="case-head">
      <h1>{rid} {tag("Merged") if merged else tag(status)}</h1>
      <p>{escape(landmark['name'])} (place {landmark['number']}), cleaned by {escape(owner)}{", next to a drain" if landmark['near_drain'] else ""}.
         Reported {nice_date(r['created_at'])} {SOURCE_WORDS.get(r['source'], '')}.</p>
    </div>
    {notices}
    <div class="case-grid">
      <div class="case-main">
        <div class="photos{' two' if len(main) > 1 else ''}">{figures}</div>
        {extra_photos}
        <section class="panel panel-pad"><h2 class="section-title">How this case has moved</h2>{render_journey(r)}</section>
      </div>
      <aside class="case-side">
        {actions}
        <section class="panel panel-pad"><h2>Health risk</h2>{risk_html}</section>
        <section class="panel panel-pad"><h2>Photo check</h2>{check}</section>
        {f'<section class="panel panel-pad"><dl class="facts">{facts}</dl></section>' if facts else ''}
      </aside>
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
    if config.PUBLIC_DEMO:   # public demo website: the stand-in after-photo, never an upload
        from core.demo import after_photo as demo_after_photo
        data = demo_after_photo()
    else:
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
    try:
        first_day = datetime.strptime(month + "-01", "%Y-%m-%d")
    except ValueError:
        return error_page("Pick a month like 2026-12.", 400, "/dashboard-b/reports/monthly")
    month_cases = cases.list_cases(month=month, sort="newest")
    month_cases.sort(key=lambda c: c["created_at"])

    def count_by(key, default):
        counts = {}
        for c in month_cases:
            value = c.get(key) or default
            counts[value] = counts.get(value, 0) + 1
        return sorted(counts.items(), key=lambda item: item[1], reverse=True)

    def bars(title, rows, colours=None):
        top = max([n for _, n in rows], default=1)
        lines = "".join(
            f'<div class="bar-row"><span>{escape(str(name))}</span><span class="bar-bg"><span class="bar" '
            f'style="width:{n / top * 100:.0f}%;background:{(colours or {}).get(name, "var(--sign)")}"></span></span><b>{n}</b></div>'
            for name, n in rows) or '<p class="muted">No cases this month.</p>'
        return f'<section class="panel panel-pad"><h2>{title}</h2><div class="bars">{lines}</div></section>'

    total = len(month_cases)
    resolved = [c for c in month_cases if c["status"] == "Resolved"]
    hours = [h for h in (cases.hours_to_clear(c) for c in resolved) if h is not None]
    if hours:
        average = sum(hours) / len(hours)
        avg_clear = f"{average / 24:.1f} days" if average >= 48 else f"{average:.0f} h"
    else:
        avg_clear = "-"
    returned = sum(1 for c in month_cases if c["returned"])
    next_month = (first_day + timedelta(days=32)).replace(day=1)
    days = (min(next_month, config.now() + timedelta(days=1)) - first_day).days if first_day <= config.now() else 0
    per_week = f"{total / max(days, 1) * 7:.1f}" if days else "-"
    merged = sum(c["duplicate_count"] for c in month_cases)
    escalated = [c for c in month_cases if c["status"] == "Escalated"]
    council = [c for c in month_cases if c["landmark"]["owner"] == "MBPJ"]
    month_name = first_day.strftime("%B %Y")

    def figure(value, label):
        return f"<div><dt>{label}</dt><dd>{value}</dd></div>"

    ledger = "".join([
        figure(total, f"Cases ({merged} duplicate report{'s' if merged != 1 else ''} merged)"),
        figure(f"{len(resolved)}" + (f" <small>{len(resolved) / total * 100:.0f}%</small>" if total else ""), "Resolved"),
        figure(avg_clear, "Average time to clear"),
        figure(f"{returned / total * 100:.0f}%" if total else "-", "Came back within 14 days"),
        figure(per_week, "Reports per week"),
        figure(len(council), "At council (MBPJ) places"),
    ])

    rows = "".join(
        f"<tr data-level='{escape(c['risk_level'] or 'None')}'><td><span class='ref'>{escape(c['ref'])}</span></td>"
        f"<td>{nice_date(c['created_at'])}</td><td>{escape(c['landmark_name'])}</td><td>{escape(c['tag_name'])}</td>"
        f"<td>{risk_cell(c)}</td><td>{tag(c['status'])}</td></tr>" for c in month_cases)
    table = (f"<table class='cases'><thead><tr><th>Case</th><th>Reported</th><th>Place</th><th>Waste type</th>"
             f"<th>Health risk</th><th>Status</th></tr></thead><tbody>{rows}</tbody></table>"
             if month_cases else "<p class='muted'>No cases this month.</p>")
    escalated_rows = "".join(
        f"<tr><td><span class='ref'>{escape(c['ref'])}</span></td><td>{escape(c['landmark_name'])}</td><td>{escape(c['tag_name'])}</td>"
        f"<td>{escape(c['escalation_note'] or '-')}</td></tr>" for c in escalated)
    escalated_html = (f"<section class='report-section'><h2>For MBPJ: escalated cases</h2>"
                      f"<table class='cases'><thead><tr><th>Case</th><th>Place</th><th>Waste type</th><th>Note</th></tr></thead>"
                      f"<tbody>{escalated_rows}</tbody></table></section>" if escalated else "")

    level_colours = {k: v for k, v in LEVEL_COLOURS.items()}
    body = f"""
    <div class="page-head">
      <div><h1>Monthly report: {escape(month_name)}</h1>
        <p>Rubbish reports at Desa Mentari, for Majlis Bandaraya Petaling Jaya (MBPJ) and the JMB/MC.</p></div>
      <form class="toolbar no-print" method="get">
        <input type="month" name="month" value="{escape(month)}" aria-label="Month">
        <button class="btn btn-line" type="submit">Show month</button>
        <button class="btn" type="button" onclick="window.print()">Save as PDF</button>
      </form>
    </div>
    <dl class="ledger">{ledger}</dl>
    <div class="report-grid">
      {bars("Cases by place", count_by("landmark_name", "-"))}
      {bars("Cases by waste type", count_by("tag_name", "Not tagged yet"))}
      {bars("Cases by status", count_by("status", "New"), STATUS_COLOURS)}
      {bars("Cases by health risk", count_by("risk_level", "Unknown"), level_colours)}
    </div>
    {escalated_html}
    <section class="report-section"><h2>Every case this month</h2>{table}</section>
    <p class="muted small footnote">Made by WasteWiseBot on {config.now().strftime("%d %B %Y, %H:%M")}. Prototype: no names or
       phone numbers are stored. The health risk weights are explained in ai_evaluation/risk.py.</p>"""
    return layout(f"Monthly report {month}", "report", body)
