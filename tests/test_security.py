from datetime import timedelta
import re

import pytest

from app import create_app
from app.config import ProductionConfig
from app.extensions import db, mail
from app.models import AdminEvent, PendingRegistration, RequestLimit, User
from app.security import audit, LIMITS
from tests.test_admin import admin, edit, reserve
from tests.test_flows import client, login


SIGNUP = dict(first_name='Nadia', last_name='Demo', username='nadia', email='nadia@example.test',
              password='NewPassword1!', confirm_password='NewPassword1!')


def signup(client):
    with mail.record_messages() as messages:
        result = client.post('/auth/register', data=SIGNUP)
        assert result.status_code == 303 and result.location == '/auth/verify-email'
        assert messages[0].recipients == [SIGNUP['email']]
        return re.search(r'\b\d{6}\b', messages[0].body)[0]


def test_verify_new_account(client):
    code = signup(client)
    with client.application.app_context():
        assert User.query.filter_by(username='nadia').first() is None
        row = PendingRegistration.query.one()
        assert row.digest != code and SIGNUP['password'] not in str(row.details)
    payload = {'code': code}
    other = client.application.test_client()
    assert other.post('/auth/verify-email', data=payload).location == '/auth/register'
    before = client.get_cookie('session').value
    assert client.post('/auth/verify-email', data=payload).location == '/auth/login'
    client.set_cookie('session', before)
    assert client.post('/auth/verify-email', data=payload).location == '/auth/register'
    with client.application.app_context():
        assert User.query.filter_by(username='nadia').one().role == 'user'
        assert PendingRegistration.query.count() == 0
    assert client.post('/auth/login', data=SIGNUP).status_code == 302


def test_expired_signup_and_cleanup(client):
    code = signup(client)
    with client.application.app_context():
        PendingRegistration.query.one().expires -= timedelta(minutes=11)
        db.session.commit()
    assert client.application.test_cli_runner().invoke(args=['purge-expired']).exit_code == 0
    assert client.post('/auth/verify-email', data={'code': code}).location == '/auth/register'


def test_failed_verification_limit(client):
    signup(client)
    for expected in [400, 400, 400, 400, 303]:
        assert client.post('/auth/verify-email', data={'code': 'bad'}).status_code == expected
    with client.application.app_context():
        assert PendingRegistration.query.count() == 0


def test_resend_signup(client, monkeypatch):
    codes = iter(['012345', '654321'])
    monkeypatch.setattr('app.controllers.auth_controller.generate_otp', lambda: next(codes))
    code = signup(client)
    with mail.record_messages() as messages:
        client.post('/auth/resend-email')
        assert not messages
        with client.application.app_context():
            PendingRegistration.query.one().sent -= timedelta(minutes=2)
            db.session.commit()
        client.post('/auth/resend-email')
        assert len(messages) == 1
    assert client.post('/auth/verify-email', data={'code': code}).status_code == 400
    assert client.post('/auth/verify-email', data={'code': '654321'}).location == '/auth/login'


def test_throttle_persists_across_clients(client, monkeypatch):
    monkeypatch.setitem(LIMITS, 'auth.login', (4, 2, 60))
    for n in range(3):
        c = client.application.test_client()
        response = c.post('/auth/login', data={'email': 'Alice', 'password': 'wrong'},
                          headers={'X-Forwarded-For': f'192.0.2.{n}'})
        assert response.status_code == (401 if n < 2 else 429)
    assert int(response.headers['Retry-After']) > 0
    with client.application.app_context():
        assert RequestLimit.query.count() == 2
        RequestLimit.query.update({'expires': 0})
        db.session.commit()
    login(client)


def test_registration_limit_and_recovery_json(client):
    for _ in range(5):
        assert client.post('/auth/register', data={'email': 'missing'}).status_code == 400
    assert client.post('/auth/register', data={'email': 'missing'}).status_code == 429
    for _ in range(6):
        result = client.post('/auth/forgot-password', data={'email': 'unknown@example.test'})
    assert result.status_code == 429 and result.json['success'] is False


def test_session_and_logout(client):
    login(client)
    assert client.get('/auth/logout').status_code == 405
    with client.session_transaction() as state:
        assert state.permanent
    client.application.config['WTF_CSRF_ENABLED'] = True
    assert client.post('/auth/logout').status_code == 400
    page = client.get('/')
    csrf = re.search('name="csrf_token" value="([^"]+)"', page.text)[1]
    assert client.post('/auth/logout', data={'csrf_token': csrf}).status_code == 303
    assert client.get('/bookings/').status_code == 302


def test_admin_events(admin):
    guest = reserve(admin)
    assert guest.get('/admin/audit').status_code == 403
    assert edit(admin).status_code == 303
    assert admin.post('/admin/bookings/1', data={'action': 'cancel'}).status_code == 303
    assert admin.post('/admin/bookings/1', data={'action': 'cancel'}).status_code == 409
    assert admin.get('/admin/bookings?export=csv').status_code == 200
    assert 'Cancel' in admin.get('/admin/audit?q=cancel').text
    with admin.application.app_context():
        assert AdminEvent.query.filter_by(action='cancel', actor_id=2).count() == 1
        assert AdminEvent.query.filter_by(action='export').count() == 1
        assert AdminEvent.query.filter_by(action='promote', actor_id=None).count() == 1
        audit('rollback', 'room', 1, cli=True)
        db.session.flush()
        db.session.rollback()
        assert not AdminEvent.query.filter_by(action='rollback').first()


def test_production_requires_configuration(monkeypatch):
    monkeypatch.setattr(ProductionConfig, 'SECRET_KEY', 'short')
    with pytest.raises(RuntimeError, match='SECRET_KEY'):
        create_app('production')
    monkeypatch.setattr(ProductionConfig, 'SECRET_KEY', 'a' * 64)
    monkeypatch.setattr(ProductionConfig, 'TRUSTED_HOSTS', [])
    with pytest.raises(RuntimeError, match='TRUSTED_HOSTS'):
        create_app('production')


def test_headers_and_redaction(client, caplog):
    @client.application.get('/error-test')
    def fail():
        raise RuntimeError('private-test-value')

    client.application.config['PROPAGATE_EXCEPTIONS'] = False
    result = client.get('/error-test')
    assert result.status_code == 500
    assert result.headers['X-Request-ID'] in caplog.text
    assert 'RuntimeError' in caplog.text
    assert 'private-test-value' not in caplog.text + result.text
    assert result.headers['X-Frame-Options'] == 'DENY'
    assert result.headers['X-Content-Type-Options'] == 'nosniff'
    assert 'no-store' in result.headers['Cache-Control']


def test_untrusted_host(client):
    client.application.config['TRUSTED_HOSTS'] = ['localhost']
    result = client.get('/', headers={'Host': 'invalid.example.test'})
    assert result.status_code == 400
    assert result.mimetype == 'text/plain'
    assert client.get('/').status_code == 200
