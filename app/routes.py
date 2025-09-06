# app/routes.py
from datetime import datetime, timedelta
from io import BytesIO
import os
from urllib.parse import urlencode

from flask import (
    Blueprint, current_app, render_template, request, redirect,
    url_for, send_file, abort, flash, jsonify
)
from dateutil import parser as dtparser
from googleapiclient.errors import HttpError
import qrcode

from .extensions import db
from .models import Participant, Event, RSVP
from .google_ops import get_event_summary, append_event_signup_row
from .google_clients import get_calendar_service

bp = Blueprint("main", __name__)

# ------------------------------------------------------------------------------
# Constants
# ------------------------------------------------------------------------------

GOOGLE_FORM_BASE = (
    "https://docs.google.com/forms/d/e/"
    "1FAIpQLSch9m2ilYbXyJqXmdbNRu0IDOqRASl8zsXFAtB7zmShkcc_Aw/viewform"
)

# Only these event titles should get a Google Form link.
# (Add more exact titles here if needed.)
ALLOWED_FORM_TITLES = {
    "CS Club + PyClubs COD Humble Data Workshop",
}

# ------------------------------------------------------------------------------
# Helpers
# ------------------------------------------------------------------------------

def _sheet_enabled() -> bool:
    return bool(
        current_app.config.get("GOOGLE_SHEETS_SPREADSHEET_ID")
        and current_app.config.get("GOOGLE_SERVICE_ACCOUNT_JSON")
    )

def _calendar_enabled() -> bool:
    cal_id = current_app.config.get("GOOGLE_CALENDAR_ID")
    sa_path = current_app.config.get("GOOGLE_SERVICE_ACCOUNT_JSON")
    return bool(cal_id and sa_path and os.path.exists(sa_path))

def _list_calendar_events(time_min_iso: str, time_max_iso: str):
    cal_id = current_app.config.get("GOOGLE_CALENDAR_ID")
    if not cal_id:
        return []
    try:
        svc = get_calendar_service().events()
        items, page_token = [], None
        while True:
            resp = svc.list(
                calendarId=cal_id,
                timeMin=time_min_iso,
                timeMax=time_max_iso,
                singleEvents=True,
                orderBy="startTime",
                pageToken=page_token,
            ).execute()
            items.extend(resp.get("items", []))
            page_token = resp.get("nextPageToken")
            if not page_token:
                break
        return items
    except HttpError as e:
        current_app.logger.error("Calendar API error: %s", e)
        return []
    except Exception as e:
        current_app.logger.exception("Calendar list failed: %s", e)
        return []

def _get_or_create_event_from_google(item):
    gid = item.get("id")
    if not gid:
        return None
    ev = Event.query.filter_by(google_event_id=gid).first()
    if not ev:
        start = (item.get("start") or {}).get("dateTime") or (item.get("start") or {}).get("date")
        end   = (item.get("end") or {}).get("dateTime")   or (item.get("end") or {}).get("date")
        start_dt = dtparser.parse(start) if start else None
        end_dt   = dtparser.parse(end) if end else None
        ev = Event(
            google_event_id=gid,
            title=item.get("summary"),
            start=start_dt,
            end=end_dt,
            location=item.get("location"),
        )
        db.session.add(ev)
        db.session.commit()
    return ev

def _form_url_for_title(title: str) -> str:
    params = {"usp": "pp_url", "event_title": title or "Event"}
    return f"{GOOGLE_FORM_BASE}?{urlencode(params)}"

def _form_url_if_allowed(title: str):
    """Return a Google Form URL only if the title is in ALLOWED_FORM_TITLES; otherwise None."""
    if not title:
        return None
    # exact match policy (what you asked for). Adjust to .strip() already applied where used.
    return _form_url_for_title(title) if title in ALLOWED_FORM_TITLES else None

def _append_row_to_sheet(row):
    if not _sheet_enabled():
        return
    try:
        append_event_signup_row(current_app.config["GOOGLE_SHEETS_SPREADSHEET_ID"], row)
    except Exception as e:
        current_app.logger.exception(e)

# ------------------------------------------------------------------------------
# Routes
# ------------------------------------------------------------------------------

@bp.route("/")
def index():
    return render_template("index.html")

# ---- Event Forms (tiles) ------------------------------------------------------

@bp.route("/event-forms")
def event_forms():
    """Show tiles of upcoming events. Only allowed titles produce a form link."""
    events_list = []
    if _calendar_enabled():
        now = datetime.utcnow()
        time_min = now.strftime("%Y-%m-%dT%H:%M:%SZ")
        time_max = (now + timedelta(days=90)).strftime("%Y-%m-%dT%H:%M:%SZ")
        items = _list_calendar_events(time_min, time_max)
        for it in items:
            title = (it.get("summary") or "(No title)").strip()
            start = (it.get("start") or {}).get("dateTime") or (it.get("start") or {}).get("date")
            end   = (it.get("end") or {}).get("dateTime") or (it.get("end") or {}).get("date")
            location = it.get("location", "")
            events_list.append({
                "id": it.get("id"),
                "title": title,
                "start": start,
                "end": end,
                "location": location,
                "form_url": _form_url_if_allowed(title),  # None for everything except the allowed title(s)
            })
    return render_template("forms.html", events=events_list, google_form_base=GOOGLE_FORM_BASE)

# ---- Prefilled Google Form links ---------------------------------------------

@bp.route("/go/form/<path:title>")
def go_form_by_title(title):
    # You can keep this route; UI only links to it when allowed.
    return redirect(_form_url_for_title(title), code=302)

@bp.route("/go/form")
def go_form_query():
    title = (request.args.get("title") or "").strip()
    if not title:
        abort(400, description="Missing title")
    return redirect(_form_url_for_title(title), code=302)

# ---- General registration -----------------------------------------------------

@bp.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        club        = request.form.get("club")
        first       = (request.form.get("first_name") or "").strip()
        last        = (request.form.get("last_name") or "").strip()
        email       = (request.form.get("email") or "").strip().lower()
        phone       = (request.form.get("phone") or "").strip()
        institution = (request.form.get("institution") or "").strip()
        role        = (request.form.get("role") or "").strip()

        if not (club and first and last and email):
            flash("Please fill all required fields.", "error")
            return redirect(url_for("main.register"))

        p = Participant(
            first_name=first, last_name=last, email=email, phone=phone,
            institution=institution, role=role, club=club
        )
        db.session.add(p)
        db.session.commit()

        _append_row_to_sheet([
            datetime.utcnow().strftime("%Y-%m-%d %H:%M:%S UTC"),
            "", "", "", "", "",                       # event cols blank
            f"{first} {last}".strip(),
            email,
            f"Club: {club}",
            ""
        ])

        return render_template("success.html", name=first, club=club)

    return render_template("register.html")

# ---- Events page (calendar + quick list) -------------------------------------

@bp.route("/events")
def events():
    events_list = []
    if _calendar_enabled():
        now = datetime.utcnow()
        time_min = now.strftime("%Y-%m-%dT%H:%M:%SZ")
        time_max = (now + timedelta(days=60)).strftime("%Y-%m-%dT%H:%M:%SZ")
        items = _list_calendar_events(time_min, time_max)
        for it in items:
            title = (it.get("summary") or "(No title)").strip()
            start = (it.get("start") or {}).get("dateTime") or (it.get("start") or {}).get("date")
            end   = (it.get("end") or {}).get("dateTime") or (it.get("end") or {}).get("date")
            events_list.append({
                "id": it.get("id"),
                "summary": title,
                "start": start,
                "end": end,
                "location": it.get("location", ""),
                # Only include register_url when allowed.
                "register_url": _form_url_if_allowed(title),
            })
    return render_template("events.html", events=events_list)

# ---- RSVP (form POST) ---------------------------------------------------------

@bp.route("/rsvp/<event_id>", methods=["POST"])
def rsvp(event_id):
    email = (request.form.get("email") or "").strip().lower()
    first = (request.form.get("first_name") or "").strip()
    last  = (request.form.get("last_name") or "").strip()
    club  = (request.form.get("club") or "").strip() or "CS Club"
    notes = (request.form.get("notes") or "").strip()

    if not email:
        abort(400, description="Email is required")

    p = Participant.query.filter_by(email=email).first()
    if not p:
        p = Participant(first_name=first or "Unknown", last_name=last, email=email, club=club)
        db.session.add(p)
        db.session.commit()

    event_name, start_str, end_str, loc, event_link = "", "", "", "", ""
    if _calendar_enabled() and event_id:
        try:
            ev_api = get_event_summary(current_app.config["GOOGLE_CALENDAR_ID"], event_id)
            if ev_api:
                event_name = ev_api.get("summary", "") or event_name
                start_str  = ev_api.get("start") or ""
                end_str    = ev_api.get("end") or ""
                loc        = ev_api.get("location", "")
                event_link = ev_api.get("htmlLink", "")
        except Exception as e:
            current_app.logger.exception(e)

    ev = Event.query.filter_by(google_event_id=event_id).first()
    if not ev:
        ev = Event(google_event_id=event_id or "placeholder", title=event_name or "TBD")
        db.session.add(ev)
        db.session.commit()

    r = RSVP(participant_id=p.id, event_id=ev.id, status="going")
    db.session.add(r)
    db.session.commit()

    attendee_name = (first + (" " + last if last else "")).strip() or f"{p.first_name} {p.last_name}".strip()
    _append_row_to_sheet([
        datetime.utcnow().isoformat(timespec="seconds") + "Z",
        event_name,
        event_id or "",
        start_str,
        end_str,
        loc,
        attendee_name,
        p.email,
        notes or "RSVP via /rsvp/<event_id>",
        event_link
    ])

    return "RSVP recorded. See you there!"

# ---- RSVP (JSON) --------------------------------------------------------------

@bp.route("/rsvp", methods=["POST"])
def rsvp_json():
    data = request.get_json(silent=True) or request.form

    event_id    = (data.get("event_id") or data.get("google_event_id") or "").strip()
    event_title = (data.get("event_title") or "").strip()
    email       = (data.get("email") or "").strip().lower()
    first_name  = (data.get("first_name") or "").strip()
    last_name   = (data.get("last_name") or "").strip()
    club        = (data.get("club") or "").strip() or "CS Club"
    notes       = (data.get("notes") or "").strip()

    if not (event_id and email):
        return jsonify({"ok": False, "error": "Missing event_id or email"}), 400

    p = Participant.query.filter_by(email=email).first()
    if not p:
        p = Participant(first_name=first_name or "Unknown", last_name=last_name, email=email, club=club)
        db.session.add(p)
        db.session.commit()

    event_name, start_str, end_str, loc, event_link = event_title, "", "", "", ""
    if _calendar_enabled():
        try:
            ev_api = get_event_summary(current_app.config["GOOGLE_CALENDAR_ID"], event_id)
            if ev_api:
                event_name = ev_api.get("summary", event_name) or event_name
                start_str  = ev_api.get("start") or ""
                end_str    = ev_api.get("end") or ""
                loc        = ev_api.get("location", "")
                event_link = ev_api.get("htmlLink", "")
        except Exception as e:
            current_app.logger.exception(e)

    ev = Event.query.filter_by(google_event_id=event_id).first()
    if not ev:
        ev = Event(google_event_id=event_id or "placeholder", title=event_name or "TBD")
        db.session.add(ev)
        db.session.commit()

    r = RSVP(participant_id=p.id, event_id=ev.id, status="going")
    db.session.add(r)
    db.session.commit()

    attendee_name = (first_name + (" " + last_name if last_name else "")).strip() or f"{p.first_name} {p.last_name}".strip()
    _append_row_to_sheet([
        datetime.utcnow().isoformat(timespec="seconds") + "Z",
        event_name,
        event_id,
        start_str,
        end_str,
        loc,
        attendee_name,
        p.email,
        notes or "RSVP via /rsvp (JSON)",
        event_link
    ])

    return jsonify({"ok": True})

# ---- QR to events page --------------------------------------------------------

@bp.route("/qr/event/<event_id>")
def qr_for_event(event_id):
    target = f"{current_app.config.get('APP_BASE_URL', '').rstrip('/')}/events"
    img = qrcode.make(target)
    bio = BytesIO()
    img.save(bio, format="PNG")
    bio.seek(0)
    return send_file(bio, mimetype="image/png")

# ---- API for FullCalendar -----------------------------------------------------

@bp.route("/api/events")
def api_events():
    if not _calendar_enabled():
        return jsonify([])

    start = request.args.get("start")
    end   = request.args.get("end")
    if not (start and end):
        now = datetime.utcnow()
        start = now.strftime("%Y-%m-%dT%H:%M:%SZ")
        end   = (now + timedelta(days=60)).strftime("%Y-%m-%dT%H:%M:%SZ")

    items = _list_calendar_events(start, end)
    out = []
    for it in items:
        title = (it.get("summary") or "(No title)").strip()
        start_val = (it.get("start") or {}).get("dateTime") or (it.get("start") or {}).get("date")
        end_val   = (it.get("end") or {}).get("dateTime") or (it.get("end") or {}).get("date")
        out.append({
            "id": it.get("id"),
            "title": title,
            "start": start_val,
            "end": end_val,
            "location": it.get("location"),
            # Only provide a link if allowed.
            "register_url": _form_url_if_allowed(title),
        })
    return jsonify(out)

# ------------------------------------------------------------------------------
# Endpoint Aliases (optional convenience)
# ------------------------------------------------------------------------------

def register_endpoint_aliases(app):
    app.add_url_rule(
        "/_alias/events", endpoint="events",
        view_func=lambda: redirect(url_for("main.events"))
    )
    app.add_url_rule(
        "/_alias/register", endpoint="register",
        view_func=lambda: redirect(url_for("main.register"))
    )
    app.add_url_rule(
        "/_alias/index", endpoint="index",
        view_func=lambda: redirect(url_for("main.index"))
    )
    app.add_url_rule(
        "/_alias/event-forms", endpoint="event_forms",
        view_func=lambda: redirect(url_for("main.event_forms"))
    )
