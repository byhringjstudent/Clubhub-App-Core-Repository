# app/google_clients.py
import os
from google.oauth2 import service_account
from googleapiclient.discovery import build

# Scopes needed: read Calendar; write Sheets
SCOPES = [
    "https://www.googleapis.com/auth/calendar.readonly",
    "https://www.googleapis.com/auth/spreadsheets",
]

def _creds_from_env():
    """
    Build service account credentials from a file path in GOOGLE_SERVICE_ACCOUNT_JSON.
    Works with a temp-file path set by wsgi.py if you're using GOOGLE_SERVICE_ACCOUNT_JSON_STR.
    """
    key_path = os.getenv("GOOGLE_SERVICE_ACCOUNT_JSON", "service_account.json")
    if not os.path.exists(key_path):
        raise FileNotFoundError(f"Service account JSON not found at: {key_path}")
    return service_account.Credentials.from_service_account_file(key_path, scopes=SCOPES)

def get_calendar_service():
    creds = _creds_from_env()
    # cache_discovery=False avoids file caching issues on some hosts
    return build("calendar", "v3", credentials=creds, cache_discovery=False)

def get_sheets_service():
    creds = _creds_from_env()
    return build("sheets", "v4", credentials=creds, cache_discovery=False)

# --- Back-compat shims (optional) ---
def list_calendar_events(service_account_json_path_unused, calendar_id, time_min_iso=None, time_max_iso=None):
    """
    Kept for back-compat with older codepaths that called this directly.
    """
    svc = get_calendar_service().events()
    kwargs = dict(calendarId=calendar_id, singleEvents=True, orderBy="startTime")
    if time_min_iso: kwargs["timeMin"] = time_min_iso
    if time_max_iso: kwargs["timeMax"] = time_max_iso

    items, page_token = [], None
    while True:
        resp = svc.list(pageToken=page_token, **kwargs).execute()
        items.extend(resp.get("items", []))
        page_token = resp.get("nextPageToken")
        if not page_token:
            break
    return items

def append_to_sheet(service_account_json_path_unused, spreadsheet_id, row_values, worksheet_title="ClubHub Registrations"):
    """
    Kept for back-compat; prefer using google_ops.append_event_signup_row().
    Ensures the worksheet exists, then appends a row.
    """
    from .google_ops import append_event_signup_row  # lazy import to avoid cycles
    return append_event_signup_row(spreadsheet_id, row_values, tab_name=worksheet_title)
