from datetime import timedelta
from io import BytesIO

from PIL import Image

from app.extensions import db, mail
from app.models import Booking, Inquiry, Outbox, Room, User
from app.stays import today
from tests.test_admin import admin, edit, reserve
from tests.test_flows import client, login


def picture():
    stream = BytesIO()
    Image.new('RGB', (100, 80), 'orange').save(stream, 'PNG')
    stream.seek(0)
    return stream, '../../room.png'


def test_photos(admin, tmp_path):
    admin.application.config['ROOM_IMAGE_ROOT'] = tmp_path
    assert edit(admin, photo=(BytesIO(b'broken'), 'not.jpg')).status_code == 400
    assert edit(admin, photo=picture()).status_code == 303
    first, = (tmp_path / 'uploads').iterdir()
    with Image.open(first) as image:
        assert image.format == 'JPEG'
    assert first.name in admin.get('/bookings/rooms/1').text
    assert edit(admin, photo=picture()).status_code == 303
    assert not first.exists()
    assert edit(admin, remove_photo='1').status_code == 303
    assert not list((tmp_path / 'uploads').iterdir())


def test_customer_access(admin):
    guest = reserve(admin)
    assert 'alice@example.com' in admin.get('/admin/customers?q=alice').text
    assert guest.get('/admin/customers').status_code == 403
    assert guest.post('/admin/customers/1', data={'action': 'block'}).status_code == 403
    assert admin.post('/admin/customers/2', data={'action': 'block'}).status_code == 404
    path = '/admin/customers/1'
    assert admin.post(path, data={'action': 'block'}).status_code == 303
    assert guest.get('/bookings/').status_code == 302
    assert admin.post(path, data={'action': 'unblock'}).status_code == 303
    assert guest.get('/bookings/').status_code == 302
    login(guest)
    assert 'Confirmed' in guest.get('/bookings/').text
    with admin.application.app_context():
        db.session.get(User, 1).is_active = False
        db.session.commit()
    assert admin.post(path, data={'action': 'unblock'}).status_code == 409


def test_booking_email(admin):
    with mail.record_messages() as messages:
        guest = reserve(admin, pending=True)
        assert admin.post('/admin/bookings/1', data={'action': 'approve'}).status_code == 303
        assert guest.post('/bookings/1/cancel').status_code == 303
        assert [m.subject.split()[-1] for m in messages] == ['confirmed', 'approved', 'cancelled']
        assert all(m.recipients == ['alice@example.com'] and 'PKR 199.90' in m.body for m in messages)


def test_rejection_email(admin):
    reserve(admin, pending=True)
    with mail.record_messages() as messages:
        admin.post('/admin/bookings/1', data={'action': 'reject', 'reason': 'Renovation'})
        assert 'rejected' in messages[0].subject and 'Renovation' in messages[0].body


def test_delivery_retry(admin, monkeypatch):
    def fail(message):
        raise OSError('Offline')

    with monkeypatch.context() as patch:
        patch.setattr(mail, 'send', fail)
        reserve(admin)
    with admin.application.app_context():
        assert Outbox.query.count() == Booking.query.count() == 1
    with mail.record_messages() as messages:
        for _ in range(2):
            assert admin.post('/admin/inquiries/retry').status_code == 303
        assert len(messages) == 1


def test_inbox(admin):
    guest = admin.application.test_client()
    data = dict(name='Alice', email='alice@example.com', subject='Arrival', message='Late train')
    assert guest.post('/contact', data=dict(data, email='invalid')).status_code == 400
    with mail.record_messages() as messages:
        assert guest.post('/contact', data=data).status_code == 303
        assert 'Late train' in admin.get('/admin/inquiries?q=train').text
        assert guest.get('/admin/inquiries').status_code == 302
        payload = dict(action='reply', reply='See you tonight')
        assert admin.post('/admin/inquiries/1', data=payload).status_code == 303
        assert admin.post('/admin/inquiries/1', data=payload).status_code == 409
        assert messages[0].recipients == ['desk@quickstay.test']
        assert messages[1].recipients == ['alice@example.com']
    with admin.application.app_context():
        assert db.session.get(Inquiry, 1).closed
    for code in (303, 303, 429):
        assert guest.post('/contact', data=data).status_code == code


def test_verified_reviews(admin):
    guest = reserve(admin)
    url = '/bookings/1/review'
    data = dict(rating='4', comment='Quiet nights')
    assert guest.post(url, data=data).status_code == 409
    assert admin.post(url, data=data).status_code == 404
    with admin.application.app_context():
        item = db.session.get(Booking, 1)
        item.check_in_date = today() - timedelta(days=4)
        item.check_out_date = today() - timedelta(days=2)
        item.status = 'cancelled'
        db.session.commit()
    assert guest.post(url, data=data).status_code == 409
    with admin.application.app_context():
        db.session.get(Booking, 1).status = 'confirmed'
        db.session.commit()
    assert 'Review your stay' in guest.get('/bookings/').text
    assert guest.post(url, data={'rating': '6'}).status_code == 400
    assert guest.post(url, data=data).status_code == 303
    assert guest.post(url, data=data).status_code == 409
    assert 'Quiet nights' in admin.get('/admin/reviews').text
    for action, expected in [('hide', 0), ('restore', 4)]:
        assert admin.post('/admin/reviews/1', data={'action': action}).status_code == 303
        for page in ['/', '/bookings/rooms/1']:
            assert ('Quiet nights' in guest.get(page).text) == bool(expected)
        with admin.application.app_context():
            assert db.session.get(Room, 1).rating == expected
