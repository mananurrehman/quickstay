from flask import Blueprint, abort, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required
from sqlalchemy.exc import IntegrityError

from app.extensions import db
from app.models import Booking, Room
from app.stays import stay

booking = Blueprint('booking', __name__, url_prefix='/bookings')


@booking.get('/', endpoint='list')
@login_required
def history():
    reservations = (Booking.query.filter_by(user_id=current_user.id)
                    .options(db.joinedload(Booking.room))
                    .order_by(Booking.created_at.desc()).all())
    return render_template('booking/history.html', bookings=reservations)


def details(room, error=None, status=200):
    return render_template('booking/room.html', room=room, fields=request.values,
                           error=error), status


@booking.get('/rooms/<int:room_id>')
def room(room_id):
    return details(Room.query.filter_by(id=room_id, status='available', currency='PKR').first_or_404())


@booking.post('/rooms/<int:room_id>')
@login_required
def reserve(room_id):
    room = Room.query.filter_by(id=room_id).with_for_update().first_or_404()
    if room.currency != 'PKR':
        abort(404)
    try:
        start, end, guests = stay(request.form)
        if guests > room.max_guests:
            raise ValueError('This room cannot accommodate that many guests.')
    except ValueError as error:
        return details(room, str(error), 400)
    if request.form.get('rate') != str(room.price_per_night):
        return details(room, 'The rate has changed. Review it before confirming.', 409)
    if not room.is_available_for_dates(start, end):
        return details(room, 'This room is unavailable for those dates.', 409)
    reservation = Booking(user_id=current_user.id, room_id=room.id, status='confirmed',
                          guests_count=guests, check_in_date=start, check_out_date=end,
                          total_price=(end - start).days * room.price_per_night)
    db.session.add(reservation)
    try:
        db.session.commit()
    except IntegrityError as exc:
        db.session.rollback()
        if getattr(exc.orig, 'pgcode', None) != '23P01':
            raise
        return details(room, 'This room was just reserved. Choose different dates.', 409)
    flash('Reservation confirmed.', 'success')
    return redirect(url_for('booking.list'), 303)


@booking.post('/<int:booking_id>/cancel')
@login_required
def cancel(booking_id):
    reservation = (Booking.query.filter_by(id=booking_id, user_id=current_user.id)
                   .with_for_update().first_or_404())
    if not reservation.can_cancel():
        abort(409)
    reservation.status = 'cancelled'
    db.session.commit()
    flash('Reservation cancelled.', 'success')
    return redirect(url_for('booking.list'), 303)
