# ClubHub App (MVP)

A minimal Flask app for club registration, event display (Google Calendar), and per-event QR for RSVP/check-in.

## Features
- Registration form -> stores to **SQLite** and optionally appends to **Google Sheets**
- Events page -> reads upcoming events from **Google Calendar** (service account)
- QR generator -> per-event image that links to the events page (extend to a check-in page later)

## Quickstart

### 1) Clone and create a virtual env
```bash
cd clubhub_app
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

### 2) Configure environment
Copy `.env.example` to `.env` and fill values:
- `SECRET_KEY` any random string
- `DATABASE_URL` default is SQLite `sqlite:///clubhub.db`
- `GOOGLE_SERVICE_ACCOUNT_JSON` path to your service account JSON file (place it in project root as `service_account.json`)
- `GOOGLE_SHEETS_SPREADSHEET_ID` your Spreadsheet ID
- `GOOGLE_CALENDAR_ID` your Calendar ID
- Share both the **Sheet** and the **Calendar** with the service account email.

### 3) Run
```bash
python app.py
# open http://localhost:5000
```

## Notes
- The `/events` page shows events for the next 60 days.
- The QR image at `/qr/event/<event_id>` currently points to the events page; update it to a dedicated check-in URL once that route is implemented.
- To extend Google Sheets headers, edit `append_to_sheet` in `app/google_clients.py` (worksheet title `ClubHub Registrations`).

## Next Steps
- Implement `/checkin/<event_id>` route to mark `RSVP.status = "checked_in"` for the current user.
- Add Google OAuth for students (cod.edu) for seamless identity.
- Add admin dashboard (authentication required) to view tallies and export CSV.
"# Clubhub-App-Core-Repository" 
