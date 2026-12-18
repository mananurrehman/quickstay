"""Single-use recovery challenges. Only opaque random tokens leave the server."""
import hashlib
import hmac
import secrets
from datetime import timedelta

from flask import Blueprint, current_app, redirect, render_template, request, session, url_for
from flask_login import current_user
from flask_wtf.csrf import CSRFError

from app.extensions import db
from app.models import User
from app.time_utils import utc_now
from app.utils import (generate_otp, send_otp_email, send_password_reset_confirmation_email,
                       validate_email, validate_password)

recovery = Blueprint('recovery', __name__, url_prefix='/auth')
LIFETIME = timedelta(minutes=10)
ACCEPTED = {'success': True, 'message': 'If eligible, you will receive a code by email.'}
INVALID = {'success': False, 'message': 'Invalid or expired code. Request a new code if needed.'}


@recovery.errorhandler(CSRFError)
def expired_form(error):
    return {'success': False, 'message': 'Reload the page and start again.'}, 400


def fingerprint(token):
    return hashlib.sha256(token.encode()).hexdigest()


def digest(token, code):
    key = current_app.secret_key
    if isinstance(key, str):
        key = key.encode()
    return hmac.new(key, f'{token}:{code}'.encode(), 'sha256').hexdigest()


def challenge():
    token = session.get('challenge')
    if token:
        return User.query.filter_by(reset_token=fingerprint(token), is_active=True).with_for_update().first()


def issue(user):
    previous = session.get('challenge')
    now = utc_now()
    token = secrets.token_urlsafe(32)
    session['challenge'] = token
    if not user or not user.is_active:
        return ACCEPTED
    if user.otp_expires_at and user.otp_expires_at > now + LIFETIME - timedelta(minutes=1):
        # Preserve the current challenge on an early resend. Never transfer a verified grant.
        if user.otp_digest and previous and user.reset_token == fingerprint(previous):
            session['challenge'] = previous
        return ACCEPTED

    code = generate_otp()
    user.reset_token = fingerprint(token)
    user.otp_digest = digest(token, code)
    user.otp_attempts = 5
    user.otp_expires_at = now + LIFETIME
    db.session.commit()
    sent, _ = send_otp_email(user.email, code, user.get_full_name())
    if not sent:
        current_app.logger.warning('Recovery email delivery failed')
        User.query.filter_by(reset_token=fingerprint(token)).update(
            {'reset_token': None, 'otp_digest': None, 'otp_expires_at': None, 'otp_attempts': None})
        db.session.commit()
    return ACCEPTED


@recovery.route('/forgot-password', methods=['GET', 'POST'])
def forgot_password():
    if request.method == 'GET':
        if current_user.is_authenticated:
            return redirect(url_for('main.home'))
        return render_template('auth/forgot-password.html')
    email = request.form.get('email', '').strip().lower()
    if not validate_email(email)[0] or len(email) > 120:
        return {'success': False, 'message': 'Enter a valid email address.'}, 400
    return issue(User.query.filter_by(email=email).with_for_update().first())


@recovery.post('/resend-otp')
def resend_otp():
    user = challenge()
    if not user or not user.otp_digest:
        return {'success': False, 'message': 'Start again with your email address.'}, 400
    return issue(user)


@recovery.post('/verify-otp')
def verify_otp():
    user = challenge()
    if not user or not user.otp_digest or user.otp_expires_at <= utc_now():
        return INVALID, 400
    code = request.form.get('otp', '').strip()
    if not hmac.compare_digest(user.otp_digest, digest(session['challenge'], code)):
        user.otp_attempts -= 1
        if not user.otp_attempts:
            user.otp_digest = None
            user.reset_token = None
        db.session.commit()
        return INVALID, 400

    # Rotate the token so even a saved pre-verification cookie cannot reset a password.
    session['challenge'] = secrets.token_urlsafe(32)
    user.reset_token = fingerprint(session['challenge'])
    user.otp_digest = None
    db.session.commit()
    return {'success': True, 'message': 'Code verified.'}


@recovery.post('/reset-password')
def reset_password():
    password = request.form.get('new_password', '').strip()
    valid, message = validate_password(password)
    if not valid or password != request.form.get('confirm_new_password'):
        return {'success': False, 'message': message or 'Passwords do not match.'}, 400
    user = challenge()
    if not user or user.otp_digest or user.otp_expires_at <= utc_now():
        return INVALID, 400
    user.set_password(password)
    db.session.commit()
    session.pop('challenge', None)
    send_password_reset_confirmation_email(user.email, user.get_full_name())
    return {'success': True, 'message': 'Password reset successfully!'}
