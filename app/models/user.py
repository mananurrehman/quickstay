import hmac
from flask import current_app
from app.time_utils import utc_now
from werkzeug.security import generate_password_hash, check_password_hash
from flask_login import UserMixin
from app.extensions import db, login_manager

class User(UserMixin, db.Model):
    __tablename__ = 'users'
    
    # ID 
    id = db.Column(db.Integer, primary_key=True)
    
    # Personal Info
    first_name = db.Column(db.String(50), nullable=False)
    last_name = db.Column(db.String(60), nullable=True)
    username = db.Column(db.String(50), unique=True, nullable=False, index=True)
    email = db.Column(db.String(120), unique=True, nullable=False, index=True)
    phone = db.Column(db.String(20), nullable=True)

    # Authentication
    password_hash = db.Column(db.String(256), nullable=False)

    # Role & Status
    role = db.Column(db.String(10), default='user', nullable=False)
    is_active = db.Column(db.Boolean, default=True, nullable=False)

    blocked_by_admin = db.Column(db.Boolean, nullable=False, default=False, server_default=db.false())
    session_version = db.Column(db.Integer, nullable=False, default=0, server_default='0')

    # OTP for password reset
    reset_token = db.Column(db.String(64), unique=True)
    otp_digest = db.Column(db.String(64))
    otp_attempts = db.Column(db.Integer)
    otp_expires_at = db.Column(db.DateTime, nullable=True)

    # Timestamp 
    create_at = db.Column(db.DateTime, default=utc_now, nullable=False)
    updated_at = db.Column(db.DateTime, default=utc_now, onupdate=utc_now)

    # Relationships (with other tables)
    bookings = db.relationship('Booking', backref='user', lazy='dynamic')
    reviews = db.relationship('Review', backref='user', lazy='dynamic')

    # Passwords Methods 

    def get_id(self):
        """Invalidate login and remember cookies when the password changes."""
        key = current_app.secret_key
        if isinstance(key, str):
            key = key.encode()
        identity = f'login:{self.id}:{self.password_hash}'
        if self.session_version:
            identity += f':{self.session_version}'
        tag = hmac.digest(key, identity.encode(), 'sha256')
        return f'{self.id}.{tag.hex()}'

    def set_password(self, password):
        try:
            self.password_hash = generate_password_hash(password)
            self.clear_reset()
        except Exception as e:
            raise ValueError(f"Error setting password{str(e)}")
    
    def check_password(self, password):
        try:
            return check_password_hash(self.password_hash, password)
        except Exception as e:
            return False
    
    def is_admin(self):
        return self.role == 'admin'
    
    def is_blocked(self):
        return not self.is_active
    
    def clear_reset(self):
        self.reset_token = self.otp_digest = self.otp_expires_at = self.otp_attempts = None

    # -- Profile Methods -- 
    def get_full_name(self):
        if self.last_name:
            return f"{self.first_name} {self.last_name}"
        return self.first_name

    def get_profile_completion(self):
        fields = [
            self.first_name,
            self.last_name,
            self.username,
            self.email,
            self.phone
        ]
        filled = sum(1 for field in fields if field)
        return int((filled / len(fields)) * 100)

    # -- Representation --
    def __repr__(self):
        return f'<User {self.username}>'