import csv
from io import StringIO

import pytest

from app.extensions import db
from app.models import Room
from app.utils import normalize_phone
from tests.test_admin import admin, edit, reserve
from tests.test_flows import client, dates, login
from tests.test_phase3 import picture


def test_receipt_is_private(client):
    login(client)
    response = client.post('/bookings/rooms/1', data=dates())
    assert response.location == '/bookings/1?confirmed=1'
    assert 'Reservation confirmed' in client.get(response.location).text
    reply = client.get('/bookings/1/receipt.pdf')
    assert reply.mimetype == 'application/pdf' and reply.data.startswith(b'%PDF')
    assert 'no-store' in reply.headers['Cache-Control']
    other = client.application.test_client()
    login(other, 'bob')
    for url in ('/bookings/1', '/bookings/1/receipt.pdf'):
        assert other.get(url).status_code == 404


def test_stay_views(admin):
    guest = reserve(admin)
    assert 'Maple' in guest.get('/bookings/?tab=upcoming').text
    result = guest.get('/bookings/rooms/1/availability', query_string=dates())
    assert result.json == {'available': False, 'rate': '99.95'}
    assert guest.post('/bookings/1/cancel').status_code == 303
    assert 'Maple' in guest.get('/bookings/?tab=cancelled').text
    assert guest.get('/bookings/rooms/1/availability', query_string=dates()).json['available']
    assert guest.get('/bookings/rooms/1/availability?guests=1').status_code == 400


def test_calendar_and_csv(admin):
    guest = reserve(admin)
    day = dates()['check_in']
    for path in ['/admin/calendar', '/admin/occupancy.csv', '/admin/bookings?export=csv']:
        assert guest.get(path).status_code == 403
    assert admin.get('/admin/calendar?month=2028-02').status_code == 200
    assert admin.get('/admin/calendar?month=2028-15').status_code == 400
    assert 'Maple' in admin.get('/admin/bookings?night=' + day).text
    assert 'Maple' not in admin.get('/admin/bookings?night=' + dates()['check_out']).text
    for period, count in [('day', 1), ('week', 7), ('month', 29)]:
        response = admin.get('/admin/occupancy.csv', query_string={
            'date': '2028-02-03' if period == 'month' else day, 'span': period})
        assert response.mimetype == 'text/csv'
        rows = list(csv.reader(StringIO(response.text)))
        assert len(rows) == count + 1
        if period != 'month':
            assert rows[1] == [day, '1', '0', '1', '99.95']
    assert '199.90' in admin.get('/admin/bookings?export=csv&status=confirmed').text
    assert '199.90' not in admin.get('/admin/bookings?export=csv&status=cancelled').text


def test_gallery(admin, tmp_path):
    admin.application.config['ROOM_IMAGE_ROOT'] = tmp_path
    assert edit(admin, gallery=[picture(), picture()]).status_code == 303
    with admin.application.app_context():
        names = db.session.get(Room, 1).gallery
    assert len(names) == 2
    assert all(name in admin.get('/bookings/rooms/1').text for name in names)
    assert edit(admin, gallery=[picture() for _ in range(4)]).status_code == 400
    assert edit(admin, remove_gallery=names[0]).status_code == 303
    assert not (tmp_path / names[0]).exists()
    assert (tmp_path / names[1]).is_file()


def test_phone_and_contact(client):
    assert normalize_phone('0300 1234567') == normalize_phone('+92 300-1234567') == '+923001234567'
    with pytest.raises(ValueError):
        normalize_phone('0300')
    client.application.config.update(HOTEL_PHONE='+92 300 1234567', HOTEL_ADDRESS='Sample street')
    assert 'Sample street' in client.get('/contact').text
    login(client)
    assert client.post('/profile/edit', data=dict(first_name='Ali', phone='0300 1234567')).status_code == 302
    assert '+923001234567' in client.get('/profile/').text
