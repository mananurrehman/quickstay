from decimal import Decimal

import pytest

from app.extensions import db
from app.models import Booking, Room, User
from tests.test_flows import client, dates, login


@pytest.fixture
def admin(client):
    result = client.application.test_cli_runner().invoke(
        args=['admin', 'promote', '--yes', 'bob@example.com'])
    assert result.exit_code == 0, result.output
    login(client, 'bob')
    return client


def room_data(**changes):
    return dict(dict(name='Garden', room_type='Deluxe', max_guests='3',
                     price_per_night='12500.50', status='available'), **changes)


def edit(client, **changes):
    with client.application.app_context():
        stamp = str(db.session.get(Room, 1).updated_at)
    return client.post('/admin/rooms/1/edit', data=room_data(version=stamp, **changes))


def reserve(admin, pending=False):
    guest = admin.application.test_client()
    login(guest)
    assert guest.post('/bookings/rooms/1', data=dates()).status_code == 303
    if pending:
        with admin.application.app_context():
            db.session.get(Booking, 1).status = 'pending'
            db.session.commit()
    return guest


def test_private_routes(client):
    assert client.get('/admin/dashboard').status_code == 302
    login(client)
    for path in ['dashboard', 'rooms', 'rooms/new', 'rooms/1/edit', 'bookings']:
        assert client.get('/admin/' + path).status_code == 403
    assert client.post('/admin/rooms/new', data=room_data()).status_code == 403
    assert client.post('/admin/bookings/1', data={'action': 'cancel'}).status_code == 403


def test_blocked_admin(admin):
    with admin.application.app_context():
        db.session.get(User, 2).is_active = False
        db.session.commit()
    assert admin.get('/admin/').status_code == 302


def test_admin_csrf(admin):
    admin.application.config['WTF_CSRF_ENABLED'] = True
    assert admin.post('/admin/rooms/new', data=room_data()).status_code == 400
    assert admin.post('/admin/bookings/1', data={'action': 'cancel'}).status_code == 400


def test_admin_inventory(admin):
    for path in ['dashboard', 'rooms', 'rooms/new', 'rooms/1/edit', 'bookings']:
        result = admin.get('/admin/' + path)
        assert result.status_code == 200
        assert 'no-store' in result.headers['Cache-Control']
    assert admin.post('/admin/rooms/new', data=room_data()).status_code == 303
    assert b'PKR 12,500.50' in admin.get('/rooms').data
    assert b'Garden' in admin.get('/admin/rooms?q=garden').data
    assert b'Maple' not in admin.get('/admin/rooms?q=garden').data
    assert edit(admin, status='archived', name='Maple').status_code == 303
    assert b'Maple' not in admin.get('/rooms').data
    assert edit(admin, name='Maple').status_code == 303
    assert b'Maple' in admin.get('/rooms').data


def test_room_validation(admin):
    for invalid in [dict(price_per_night='NaN'), dict(max_guests='0'), dict(status='fake'),
                    dict(price_per_night='0'), dict(room_type='Other'), dict(name=' ')]:
        assert admin.post('/admin/rooms/new', data=room_data(**invalid)).status_code == 400
    assert admin.post('/admin/rooms/1/edit', data=room_data(version='stale')).status_code == 400


def test_room_guards_and_cancellation(admin):
    guest = reserve(admin)
    assert edit(admin, status='maintenance').status_code == 400
    assert edit(admin, max_guests='1').status_code == 400
    assert edit(admin).status_code == 303
    assert b'PKR 199.90' in guest.get('/bookings/').data
    assert b'PKR 199.90' in admin.get('/admin/dashboard').data
    assert b'alice@example.com' in admin.get('/admin/bookings?q=alice&status=confirmed').data
    assert b'alice@example.com' not in admin.get('/admin/bookings?q=bob').data
    for status in (303, 409):
        assert admin.post('/admin/bookings/1', data={'action': 'cancel'}).status_code == status
    assert edit(admin, status='maintenance').status_code == 303
    assert b'Cancelled' in guest.get('/bookings/').data


def test_approve(admin):
    guest = reserve(admin, pending=True)
    assert admin.post('/admin/bookings/1', data={'action': 'approve'}).status_code == 303
    assert b'Confirmed' in guest.get('/bookings/').data
    assert admin.post('/admin/bookings/1', data={'action': 'reject', 'reason': 'Too late'}).status_code == 409


def test_reject(admin):
    guest = reserve(admin, pending=True)
    assert admin.post('/admin/bookings/1', data={'action': 'reject'}).status_code == 400
    assert admin.post('/admin/bookings/1', data={'action': 'reject', 'reason': 'Repairs'}).status_code == 303
    assert b'Repairs' in guest.get('/bookings/').data


def test_legacy_currency(admin):
    guest = reserve(admin)
    with admin.application.app_context():
        db.session.get(Room, 1).currency = 'USD'
        db.session.get(Booking, 1).currency = 'USD'
        db.session.commit()
    assert b'Maple' not in guest.get('/rooms').data
    assert guest.post('/bookings/rooms/1', data=dates()).status_code == 404
    assert b'USD 99.95' in admin.get('/admin/rooms?status=unpriced').data
    assert edit(admin).status_code == 303
    assert b'USD 199.90' in guest.get('/bookings/').data
    assert b'PKR 12,500.50' in guest.get('/bookings/rooms/1').data
    with admin.application.app_context():
        assert db.session.get(Room, 1).price_per_night == Decimal('12500.50')
