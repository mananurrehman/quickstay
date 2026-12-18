"""Shared request controls for the web app and the production WSGI entrypoint."""
import hmac
import ipaddress
import logging
import secrets
import time
import traceback

import click
from flask import Flask, g, request, session, render_template
from flask_login import current_user
from sqlalchemy import case, delete
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from werkzeug.middleware.proxy_fix import ProxyFix

from .extensions import db
from .models import AdminEvent, PendingRegistration, RequestLimit
from .time_utils import utc_now

# Maximum requests per source, per submitted identifier, and interval in seconds.
LIMITS = {
    'auth.login': (40, 10, 900),
    'auth.register': (12, 5, 3600),
    'auth.verify_email': (30, 0, 900),
    'auth.resend_email': (10, 0, 3600),
    'recovery.forgot_password': (15, 5, 900),
    'recovery.resend_otp': (12, 0, 900),
    'recovery.verify_otp': (30, 0, 900),
    'recovery.reset_password': (15, 0, 900),
    'main.contact': (20, 0, 600),
    'profile.change_password': (15, 0, 900),
}


class QuickStay(Flask):
    def log_exception(self, exc_info):
        # SQL exceptions can include bound values, including hashes and verification material.
        frames = traceback.extract_tb(exc_info[2])
        location = ' > '.join(f'{f.name}:{f.lineno}' for f in frames[-8:])
        self.logger.error('request_id=%s endpoint=%s failure=%s location=%s',
                          g.get('request_id'), request.endpoint, exc_info[0].__name__, location)


def audit(action, target, target_id=None, *, cli=False):
    """Write in the same database transaction as the administrative change."""
    db.session.add(AdminEvent(actor_id=None if cli else current_user.id,
                              action=action, target=target, target_id=target_id))


def clean_expired():
    db.session.execute(delete(RequestLimit).where(RequestLimit.expires <= int(time.time())))
    db.session.execute(delete(PendingRegistration).where(PendingRegistration.expires <= utc_now()))
    db.session.commit()


def hit(key, limit, seconds):
    now = int(time.time())
    table = RequestLimit.__table__
    insert = sqlite_insert if db.engine.dialect.name == 'sqlite' else pg_insert
    expired = table.c.expires <= now
    statement = insert(table).values(key=key, hits=1, expires=now + seconds)
    statement = statement.on_conflict_do_update(
        index_elements=[table.c.key],
        set_={'hits': case((expired, 1), else_=table.c.hits + 1),
              'expires': case((expired, now + seconds), else_=table.c.expires)}
    ).returning(table.c.hits, table.c.expires)
    # Attempts must survive a later validation failure or rollback.
    with db.engine.begin() as connection:
        count, expiry = connection.execute(statement).one()
    return max(1, expiry - now) if count > limit else 0


def throttle(app):
    source_limit, account_limit, duration = LIMITS[request.endpoint]
    address = ipaddress.ip_address(request.remote_addr or '127.0.0.1')
    source = str(address) if address.version == 4 else str(ipaddress.ip_network((address, 64), strict=False))
    secret = app.secret_key
    if isinstance(secret, str):
        secret = secret.encode()

    def check(kind, identifier, limit):
        data = f'limit:{request.endpoint}:{kind}:{identifier}'.encode()
        return hit(hmac.digest(secret, data, 'sha256').hex(), limit, duration)

    wait = check('source', source, source_limit)
    if not wait and account_limit:
        identifier = request.form.get('email', '').strip().casefold()
        if identifier:
            wait = check('identity', identifier, account_limit)
    if wait:
        message = f'Too many attempts. Try again in {(wait + 59) // 60} minutes.'
        if request.blueprint == 'recovery':
            body = {'success': False, 'message': message}
        else:
            body = render_template('extra/limit.html', message=message)
        return body, 429, {'Retry-After': str(wait)}


def configure_security(app):
    app.logger.setLevel(logging.INFO)
    if app.config.get('PRODUCTION'):
        if not isinstance(app.secret_key, str) or len(app.secret_key) < 32:
            raise RuntimeError('Production requires a random SECRET_KEY of at least 32 characters.')
        if not app.config['TRUSTED_HOSTS']:
            raise RuntimeError('Set TRUSTED_HOSTS to the production hostname(s).')
        if not app.config['SQLALCHEMY_DATABASE_URI'].startswith(('postgresql:', 'postgresql+')):
            raise RuntimeError('Production requires a PostgreSQL DATABASE_URL.')
        if not all(app.config.get(key) for key in ('MAIL_SERVER', 'MAIL_USERNAME', 'MAIL_PASSWORD')):
            raise RuntimeError('Configure production SMTP before enabling registrations.')
        hops = app.config['TRUSTED_PROXY_HOPS']
        if hops < 0:
            raise RuntimeError('TRUSTED_PROXY_HOPS must be nonnegative.')
        if hops:
            app.wsgi_app = ProxyFix(app.wsgi_app, x_for=hops, x_proto=hops)

    @app.cli.command('purge-expired')
    def purge_expired():
        """Delete expired registration challenges and throttle buckets."""
        clean_expired()
        click.echo('Expired security records removed.')

    @app.before_request
    def prepare():
        g.request_id = secrets.token_hex(12)
        g.started = time.monotonic()
        if request.method == 'POST' and request.endpoint != 'admin_dashboard.edit_room':
            request.max_content_length = 128 * 1024
        if request.method == 'POST' and request.endpoint in LIMITS:
            if secrets.randbelow(100) == 0:
                clean_expired()
            return throttle(app)

    @app.after_request
    def finish(response):
        headers = response.headers
        headers['X-Request-ID'] = g.get('request_id', '')
        headers['X-Content-Type-Options'] = 'nosniff'
        headers['X-Frame-Options'] = 'DENY'
        headers['Referrer-Policy'] = 'same-origin'
        headers['Permissions-Policy'] = 'camera=(), microphone=(), geolocation=()'
        headers['Content-Security-Policy'] = (
            "base-uri 'self'; frame-ancestors 'none'; object-src 'none'; form-action 'self'")
        if app.config.get('PRODUCTION'):
            headers['Strict-Transport-Security'] = 'max-age=31536000'
        if request.endpoint != 'static':
            headers['Cache-Control'] = 'private, no-store'
        if response.status_code >= 400 or request.method != 'GET':
            level = logging.WARNING if response.status_code >= 400 else logging.INFO
            app.logger.log(level, 'request_id=%s method=%s endpoint=%s status=%s duration_ms=%d',
                           g.get('request_id'), request.method, request.endpoint, response.status_code,
                           1000 * (time.monotonic() - g.get('started', time.monotonic())))
        return response

    @app.before_request
    def refresh_session():
        if session.get('_user_id') and not session.permanent:
            session.permanent = True
