"""Registration, email ownership checks and sign-in."""
import hmac
import re
import secrets
from datetime import timedelta
from urllib.parse import urlsplit

from flask import Blueprint, current_app, flash, redirect, render_template, request, session, url_for
from flask_login import current_user, login_required, login_user, logout_user
from flask_mail import Message
from sqlalchemy.exc import IntegrityError
from werkzeug.security import check_password_hash, generate_password_hash

from app.extensions import db, mail
from app.models import PendingRegistration, User
from app.time_utils import utc_now
from app.utils import (generate_otp, normalize_phone, send_welcome_email, validate_email,
                       validate_password, validate_username)
from .recovery import digest, fingerprint

auth = Blueprint('auth', __name__, url_prefix='/auth')
DUMMY_HASH = generate_password_hash(secrets.token_urlsafe(32))


def send_code(token, details, pending=None):
    now = utc_now()
    code = generate_otp()
    if pending is None:
        pending = PendingRegistration(token=fingerprint(token), details=details)
        db.session.add(pending)
    pending.digest = digest(token, code)
    pending.expires = now + timedelta(minutes=10)
    pending.sent = now
    pending.attempts = 5
    db.session.commit()
    session['signup'] = token
    try:
        mail.send(Message('Verify your QuickStay email', recipients=[details['email']],
                          body=f'Your QuickStay verification code is {code}.\n\n'
                               'Use it in the browser where you signed up within ten minutes. '
                               'Do not share it. If you did not register, ignore this email.'))
    except Exception:
        current_app.logger.warning('Registration mail delivery failed')
        flash('Delivery failed. Wait a minute and request a new code.', 'danger')
    else:
        flash('Check your email for the six-digit code.', 'success')
    return redirect(url_for('auth.verify_email'), 303)


@auth.route('/register', methods=['GET', 'POST'])
def register():
    if current_user.is_authenticated:
        return redirect(url_for('main.home'))
    if request.method == 'GET':
        return render_template('auth/register.html')
    details = {key: request.form.get(key, '').strip()
               for key in ('first_name', 'last_name', 'email', 'username', 'phone')}
    details['email'] = details['email'].lower()
    password = request.form.get('password', '').strip()
    errors = []
    if not 2 <= len(details['first_name']) <= 50 or len(details['last_name']) > 60:
        errors.append('Use 2 to 50 characters for the first name and up to 60 for the last name.')
    if len(details['email']) > 120:
        errors.append('Email must be 120 characters or fewer.')
    for validator, value in [(validate_username, details['username']), (validate_email, details['email']),
                             (validate_password, password)]:
        valid, message = validator(value)
        if not valid:
            errors.append(message)
    try:
        details['phone'] = normalize_phone(details['phone']) or None
    except ValueError as exc:
        errors.append(str(exc))
    if password != request.form.get('confirm_password', '').strip():
        errors.append('Passwords do not match.')
    if errors:
        for message in errors:
            flash(message, 'danger')
        return render_template('auth/register.html'), 400
    if User.query.filter((User.email == details['email']) | (User.username == details['username'])).first():
        flash('That username or email is unavailable. Try signing in or recovering your account.', 'danger')
        return render_template('auth/register.html'), 409
    previous = session.pop('signup', None)
    if previous:
        PendingRegistration.query.filter_by(token=fingerprint(previous)).delete()
    details['password_hash'] = generate_password_hash(password)
    return send_code(secrets.token_urlsafe(32), details)


def pending_signup():
    token = session.get('signup')
    if not token or current_user.is_authenticated:
        return None
    row = PendingRegistration.query.filter_by(token=fingerprint(token)).with_for_update().first()
    if row and row.expires > utc_now():
        return row
    if row:
        db.session.delete(row)
        db.session.commit()
    session.pop('signup', None)
    return None


def restart():
    flash('Start registration again to request a fresh code.', 'danger')
    return redirect(url_for('auth.register'), 303)


@auth.post('/resend-email')
def resend_email():
    row = pending_signup()
    if not row:
        return restart()
    if row.sent + timedelta(minutes=1) > utc_now():
        flash('Wait one minute between emails.', 'info')
        return redirect(url_for('auth.verify_email'), 303)
    return send_code(session['signup'], row.details, row)


@auth.route('/verify-email', methods=['GET', 'POST'])
def verify_email():
    row = pending_signup()
    if not row:
        return restart()
    if request.method == 'GET':
        return render_template('auth/verify.html', email=row.details['email'])
    code = request.form.get('code', '').strip()
    if not hmac.compare_digest(row.digest, digest(session['signup'], code)):
        row.attempts -= 1
        if not row.attempts:
            db.session.delete(row)
            db.session.commit()
            session.pop('signup', None)
            return restart()
        db.session.commit()
        flash('Incorrect verification code.', 'danger')
        return render_template('auth/verify.html', email=row.details['email']), 400
    user = User(**row.details, role='user')
    db.session.add(user)
    db.session.delete(row)
    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        session.pop('signup', None)
        return restart()
    session.pop('signup', None)
    if not send_welcome_email(user.email, user.username)[0]:
        current_app.logger.warning('Welcome message delivery failed')
    flash('Email verified. Sign in to continue.', 'success')
    return redirect(url_for('auth.login'), 303)


@auth.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('main.home'))
    if request.method == 'GET':
        return render_template('auth/login.html')
    identifier = request.form.get('email', '').strip()
    password = request.form.get('password', '').strip()
    user = User.query.filter((User.username == identifier) | (User.email == identifier.lower())).first()
    valid = user.check_password(password) if user else check_password_hash(DUMMY_HASH, password)
    if not user or not valid or not user.is_active:
        flash('Unable to sign in. Check your details or contact support.', 'danger')
        return render_template('auth/login.html'), 401
    session.clear()
    session.permanent = True
    remember = request.form.get('remember') == 'on' and not user.is_admin()
    login_user(user, remember=remember)
    if not remember:
        session['_remember'] = 'clear'
    flash(f'Welcome back, {user.get_full_name()}!', 'success')
    target = request.args.get('next', '')
    if re.match(r'^/(?!/)', target) and not re.search(r'[\\\x00-\x20]', target) and not urlsplit(target).netloc:
        return redirect(target)
    return redirect(url_for('main.home'))


@auth.post('/logout')
@login_required
def logout():
    session.clear()
    logout_user()
    flash('You have been signed out.', 'info')
    return redirect(url_for('main.home'), 303)
