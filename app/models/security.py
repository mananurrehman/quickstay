from app.extensions import db
from app.time_utils import utc_now


class RequestLimit(db.Model):
    __tablename__ = 'request_limits'
    key = db.Column(db.String(64), primary_key=True)
    expires = db.Column(db.BigInteger, nullable=False, index=True)
    hits = db.Column(db.Integer, nullable=False)


class PendingRegistration(db.Model):
    __tablename__ = 'pending_registrations'
    token = db.Column(db.String(64), primary_key=True)
    digest = db.Column(db.String(64), nullable=False)
    expires = db.Column(db.DateTime, nullable=False, index=True)
    sent = db.Column(db.DateTime, nullable=False)
    attempts = db.Column(db.Integer, nullable=False)
    details = db.Column(db.JSON, nullable=False)


class AdminEvent(db.Model):
    __tablename__ = 'admin_events'
    id = db.Column(db.Integer, primary_key=True)
    actor_id = db.Column(db.Integer)
    action = db.Column(db.String(64), nullable=False)
    target = db.Column(db.String(32), nullable=False)
    target_id = db.Column(db.Integer)
    created_at = db.Column(db.DateTime, nullable=False, default=utc_now)
