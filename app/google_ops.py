# app/google_ops.py
from typing import List, Optional, Dict, Any
from .google_clients import get_calendar_service, get_sheets_service

CLUBHUB_TAB = "ClubHub Registrations"
HEADERS = [
    "Timestamp", "Event Name", "Event ID", "Start", "End", "Location",
    "Attendee Name", "Attendee Email", "Notes", "Event Link"
]

def _ensure_tab_exists(spreadsheet_id: str, tab_name: str = CLUBHUB_TAB):
    sheets = get_sheets_service().spreadsheets()
    meta = sheets.get(spreadsheetId=spreadsheet_id).execute()
    titles = {s["properties"]["title"] for s in meta.get("sheets", [])}
    if tab_name in titles:
        return

    # Create the sheet/tab
    requests = [{"addSheet": {"properties": {"title": tab_name}}}]
    sheets.batchUpdate(spreadsheetId=spreadsheet_id, body={"requests": requests}).execute()

    # Write headers into row 1
    sheets.values().update(
        spreadsheetId=spreadsheet_id,
        range=f"{tab_name}!A1",
        valueInputOption="USER_ENTERED",
        body={"values": [HEADERS]},
    ).execute()

def append_event_signup_row(spreadsheet_id: str, row_values: List[str], tab_name: str = CLUBHUB_TAB):
    """Append a row to the tab (auto-creates with headers if missing)."""
    _ensure_tab_exists(spreadsheet_id, tab_name)
    values = get_sheets_service().spreadsheets().values()
    return values.append(
        spreadsheetId=spreadsheet_id,
        range=f"{tab_name}!A:Z",
        valueInputOption="USER_ENTERED",
        insertDataOption="INSERT_ROWS",
        body={"values": [row_values]},
    ).execute()

def get_event_summary(calendar_id: str, event_id: str) -> Optional[Dict[str, Any]]:
    """
    Returns a dict {id, summary, start, end, location, htmlLink} for the event, or None if not found.
    """
    cal = get_calendar_service().events()
    try:
        ev = cal.get(calendarId=calendar_id, eventId=event_id).execute()
    except Exception:
        return None

    def to_when(obj):
        return (obj or {}).get("dateTime") or (obj or {}).get("date") or ""

    return {
        "id": ev.get("id", ""),
        "summary": ev.get("summary", ""),
        "location": ev.get("location", ""),
        "start": to_when(ev.get("start")),
        "end": to_when(ev.get("end")),
        "htmlLink": ev.get("htmlLink", ""),
    }
