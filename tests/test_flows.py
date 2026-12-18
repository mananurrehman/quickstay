from datetime import timedelta
from decimal import Decimal

import pytest

from app import create_app
from app.extensions import db
from app.models import Booking, Room, User
from datetime import datetime, timezone


@pytest.fixture
def client(monkeypatch):
    from app.controllers import recovery
    monkeypatch.setattr(recovery, 'generate_otp', lambda: '012345')
    monkeypatch.setattr(recovery, 'send_otp_email', lambda *args: (True, ''))
    monkeypatch.setattr(recovery, 'send_password_reset_confirmation_email', lambda *args: None)
    app = create_app('testing')
    app.config['HOTEL_TIMEZONE'] = 'UTC'
    app.config['WTF_CSRF_ENABLED'] = False
    with app.app_context():
        db.create_all()
        for name in ['alice', 'bob']:
            user = User(username=name, first_name=name, email=name + '@example.com')
            user.set_password('Original1!')
            db.session.add(user)
        db.session.add_all([
            Room(name='Maple', room_type='Family', max_guests=4, price_per_night=Decimal('99.95')),
            Room(name='Oak', room_type='Standard', max_guests=1, price_per_night=55),
            Room(name='Elm', room_type='Family', status='maintenance', price_per_night=99),
        ])
        db.session.commit()
    yield app.test_client()


def login(client, name='alice'):
    assert client.post('/auth/login', data={'email': name, 'password': 'Original1!'}).status_code == 302


def dates():
    return dict(check_in=str(datetime.now(timezone.utc).date() + timedelta(days=2)), check_out=str(datetime.now(timezone.utc).date() + timedelta(days=4)),
                guests='2', rate='99.95')


def test_search(client):
    query = dict(dates(), room_type='Family', min_price='90', max_price='99.95')
    response = client.get('/rooms', query_string=query)
    assert response.status_code == 200
    assert b'Maple' in response.data and b'Elm' not in response.data and b'Oak' not in response.data
    assert b'No rooms found' in client.get('/rooms?max_price=10').data
    assert b'Maple' in client.get('/bookings/rooms/1').data
    for invalid in ['min_price=NaN', 'max_price=-1', 'guests=0', 'check_in=oops', 'min_price=2&max_price=1']:
        assert client.get('/rooms?' + invalid).status_code == 400


def test_reservation(client):
    url = '/bookings/rooms/1'
    assert client.post(url, data=dates()).status_code == 302
    login(client)
    for fields in [dict(guests='5'), dict(check_out=dates()['check_in']), dict(check_in='2000-01-01')]:
        assert client.post(url, data=dict(dates(), **fields)).status_code == 400
    assert client.post(url, data=dict(dates(), rate='0')).status_code == 409
    assert client.post('/bookings/rooms/3', data=dict(dates(), rate='99.00')).status_code == 409
    assert client.post(url, data=dict(dates(), total_price='0')).status_code == 303
    assert b'199.90' in client.get('/bookings/').data
    assert b'Maple' not in client.get('/rooms', query_string=dates()).data
    assert client.post(url, data=dates()).status_code == 409
    adjacent = dict(dates(), check_in=dates()['check_out'], check_out=str(datetime.now(timezone.utc).date() + timedelta(days=5)))
    assert b'Maple' in client.get('/rooms', query_string=adjacent).data
    other = client.application.test_client()
    login(other, 'bob')
    assert b'Maple' not in other.get('/bookings/').data
    assert other.post('/bookings/1/cancel').status_code == 404
    assert client.post('/bookings/1/cancel').status_code == 303
    assert other.post(url, data=dates()).status_code == 303
    with client.application.app_context():
        assert Booking.query.filter_by(status='confirmed').count() == 1


def request_code(client, email='alice@example.com'):
    return client.post('/auth/forgot-password', data={'email': email})


def verify(client, code='012345'):
    return client.post('/auth/verify-otp', data={'otp': code})


def reset(client):
    return client.post('/auth/reset-password', data=dict(new_password='Changed1!', confirm_new_password='Changed1!'))


def test_recovery(client):
    assert client.get('/auth/forgot-password').status_code == 200
    assert request_code(client, 'absent@example.com').json == request_code(client).json
    assert reset(client).status_code == 400
    assert verify(client).status_code == 200
    cookie = client.get_cookie('session').value
    assert reset(client).status_code == 200
    client.set_cookie('session', cookie)
    assert reset(client).status_code == 400
    with client.application.app_context():
        assert db.session.get(User, 1).check_password('Changed1!')


def test_account_switch(client):
    request_code(client)
    assert verify(client).status_code == 200
    request_code(client, 'bob@example.com')
    assert reset(client).status_code == 400


def test_attempt_limit(client):
    request_code(client)
    for _ in range(5):
        assert verify(client, '999999').status_code == 400
    assert verify(client).status_code == 400


def test_expiry_after_verification(client):
    request_code(client)
    assert verify(client).status_code == 200
    with client.application.app_context():
        db.session.get(User, 1).otp_expires_at -= timedelta(hours=1)
        db.session.commit()
    assert reset(client).status_code == 400


def test_csrf(client):
    client.application.config['WTF_CSRF_ENABLED'] = True
    assert request_code(client).status_code == 400
    assert request_code(client).is_json
    assert client.post('/bookings/rooms/1', data=dates()).status_code == 400


def test_reset_revokes_previous_login(client):
    signed_in = client.application.test_client()
    login(signed_in)
    assert signed_in.get('/bookings/').status_code == 200
    request_code(client)
    assert verify(client).status_code == 200
    assert reset(client).status_code == 200
    assert signed_in.get('/bookings/').status_code == 302


def test_resend_rotates_challenge(client, monkeypatch):
    from app.controllers import recovery
    request_code(client)
    old = client.get_cookie('session').value
    with client.application.app_context():
        db.session.get(User, 1).otp_expires_at -= timedelta(minutes=2)
        db.session.commit()
    monkeypatch.setattr(recovery, 'generate_otp', lambda: '987654')
    assert client.post('/auth/resend-otp').status_code == 200
    stale = client.application.test_client()
    stale.set_cookie('session', old)
    assert verify(stale).status_code == 400
    assert verify(client).status_code == 400
    assert verify(client, '987654').status_code == 200


def test_expired_code(client):
    request_code(client)
    with client.application.app_context():
        db.session.get(User, 1).otp_expires_at -= timedelta(minutes=11)
        db.session.commit()
    assert verify(client).status_code == 400


def test_delivery_failure(client, monkeypatch):
    from app.controllers import recovery
    monkeypatch.setattr(recovery, 'send_otp_email', lambda *args: (False, 'failed'))
    assert request_code(client).json == request_code(client, 'absent@example.com').json
    assert verify(client).status_code == 400
    with client.application.app_context():
        assert db.session.get(User, 1).reset_token is None


def test_featured_rooms(client):
    home = client.get('/')
    assert home.status_code == 200
    assert b'Maple' in home.data and b'Elm' not in home.data
    assert b'/bookings/rooms/1?' in home.data
