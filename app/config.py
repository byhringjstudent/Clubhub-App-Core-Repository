import os
from dotenv import load_dotenv

load_dotenv()

class Config:
    SECRET_KEY = os.getenv("SECRET_KEY","dev")
    SQLALCHEMY_DATABASE_URI = os.getenv("DATABASE_URL","sqlite:///clubhub.db")
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    # Google
    GOOGLE_SERVICE_ACCOUNT_JSON = os.getenv("GOOGLE_SERVICE_ACCOUNT_JSON","service_account.json")
    GOOGLE_SHEETS_SPREADSHEET_ID = os.getenv("GOOGLE_SHEETS_SPREADSHEET_ID","")
    GOOGLE_CALENDAR_ID = os.getenv("GOOGLE_CALENDAR_ID","")

    APP_BASE_URL = os.getenv("APP_BASE_URL","http://localhost:5000")
