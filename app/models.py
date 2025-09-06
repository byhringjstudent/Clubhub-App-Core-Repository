from datetime import datetime
from .extensions import db

class Participant(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    first_name = db.Column(db.String(80), nullable=False)
    last_name = db.Column(db.String(80), nullable=False)
    email = db.Column(db.String(120), nullable=False, index=True)
    phone = db.Column(db.String(40))
    institution = db.Column(db.String(160))
    role = db.Column(db.String(40))
    club = db.Column(db.String(40))  # "CS Club" or "PyClubs COD"
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

class Event(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    google_event_id = db.Column(db.String(128), index=True)  # reference to Google Calendar event
    title = db.Column(db.String(200))
    start = db.Column(db.DateTime)
    end = db.Column(db.DateTime)
    location = db.Column(db.String(200))

class RSVP(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    participant_id = db.Column(db.Integer, db.ForeignKey('participant.id'), nullable=False)
    event_id = db.Column(db.Integer, db.ForeignKey('event.id'), nullable=False)
    status = db.Column(db.String(20), default='going')  # going / maybe / not_going / checked_in
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
