from flask import Blueprint, abort, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required
from sqlalchemy.exc import IntegrityError

from app.extensions import db
from app.models import Booking, Room, Review
from app.notifications import booking_notice
from app.stays import stay, today

booking = Blueprint('booking', __name__, url_prefix='/bookings')


@booking.get('/', endpoint='list')
@login_required
def history():
    reservations = (Booking.query.filter_by(user_id=current_user.id)
                    .options(db.joinedload(Booking.room), db.joinedload(Booking.review))
                    .order_by(Booking.created_at.desc()).all())
    return render_template('booking/history.html', bookings=reservations)


def details(room, error=None, status=200):
    reviews = (room.reviews.filter(Review.hidden.is_(False), Review.booking_id.isnot(None))
               .order_by(Review.id.desc()).paginate(per_page=10, error_out=False))
    return render_template('booking/room.html', room=room, fields=request.values, reviews=reviews,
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
        booking_notice(reservation, 'confirmed')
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
    booking_notice(reservation, 'cancelled')
    flash('Reservation cancelled.', 'success')
    return redirect(url_for('booking.list'), 303)


@booking.post('/<int:booking_id>/review')
@login_required
def review(booking_id):
    stay_record = (Booking.query.filter_by(id=booking_id, user_id=current_user.id)
                   .with_for_update().first_or_404())
    if stay_record.status != 'confirmed' or stay_record.check_out_date > today() or stay_record.review:
        abort(409, 'Only completed, unreviewed stays can be reviewed.')
    rating = request.form.get('rating', type=int)
    comment = request.form.get('comment', '').strip()
    if rating not in range(1, 6) or len(comment) > 1500:
        abort(400, 'Choose a rating of 1 to 5 and use at most 1,500 characters.')
    room = Room.query.filter_by(id=stay_record.room_id).with_for_update().one()
    db.session.add(Review(booking_id=stay_record.id, user_id=current_user.id, room_id=room.id,
                          rating=rating, comment=comment))
    db.session.flush()
    room.update_rating()
    db.session.commit()
    flash('Thank you for reviewing your stay.', 'success')
    return redirect(url_for('booking.list'), 303)
