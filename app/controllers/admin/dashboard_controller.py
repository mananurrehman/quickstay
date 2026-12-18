import click
from flask import Blueprint, abort, current_app, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required
from sqlalchemy import or_

from app.extensions import db
from app.models import Booking, Room, User
from app.stays import price, today

admin_dashboard = Blueprint('admin_dashboard', __name__, url_prefix='/admin', cli_group='admin')
TYPES = ('Standard', 'Deluxe', 'Premium', 'Family')
ROOM_STATES = ('available', 'maintenance', 'archived')
BOOKING_STATES = ('pending', 'confirmed', 'rejected', 'cancelled')


@admin_dashboard.cli.command('promote')
@click.argument('email')
@click.confirmation_option(prompt='Grant this account administrator access?')
def promote(email):
    """Grant admin access to an existing active account."""
    user = User.query.filter_by(email=email.strip().lower(), is_active=True).first()
    if not user:
        raise click.ClickException('No active account found.')
    user.role = 'admin'
    db.session.commit()
    click.echo(f'Administrator access enabled for {user.username}.')


@admin_dashboard.before_request
@login_required
def require_admin():
    if not current_user.is_active or not current_user.is_admin():
        abort(403)


@admin_dashboard.after_request
def private(response):
    response.headers['Cache-Control'] = 'private, no-store'
    return response


def booking_query():
    return Booking.query.options(db.joinedload(Booking.user), db.joinedload(Booking.room))


@admin_dashboard.get('/')
@admin_dashboard.get('/dashboard')
def dashboard():
    day = today()
    confirmed = Booking.query.filter_by(status='confirmed')
    arrivals = confirmed.filter_by(check_in_date=day).count()
    departures = confirmed.filter_by(check_out_date=day).count()
    occupied = confirmed.filter(Booking.check_in_date <= day, Booking.check_out_date > day).count()
    value = confirmed.filter(Booking.currency == 'PKR', Booking.check_out_date > day).with_entities(
        db.func.sum(Booking.total_price)).scalar() or 0
    return render_template('admin/dashboard.html', arrivals=arrivals, departures=departures,
                           occupied=occupied, value=value,
                           pending=Booking.query.filter_by(status='pending').count(),
                           unpriced=Room.query.filter_by(currency='USD').count(),
                           recent=booking_query().order_by(Booking.id.desc()).limit(6).all())


@admin_dashboard.get('/rooms')
def rooms():
    query = Room.query
    state = request.args.get('status')
    if state == 'unpriced':
        query = query.filter_by(currency='USD')
    elif state in ROOM_STATES:
        query = query.filter_by(status=state)
    term = request.args.get('q', '').strip()
    if term:
        query = query.filter(Room.name.icontains(term, autoescape=True))
    page = query.order_by(Room.id.desc()).paginate(per_page=20)
    return render_template('admin/rooms.html', page=page, states=ROOM_STATES + ('unpriced',))


def validate_room(room, form):
    name = form.get('name', '').strip()
    category = form.get('room_type')
    state = form.get('status')
    size = form.get('room_size', '').strip()
    capacity = form.get('max_guests', type=int)
    rate = price(form.get('price_per_night'))
    if not name or len(name) > 100 or len(size) > 20:
        raise ValueError('Enter a room name up to 100 characters and a size up to 20 characters.')
    if category not in TYPES or state not in ROOM_STATES:
        raise ValueError('Select a valid room type and status.')
    if not capacity or not 1 <= capacity <= 9999 or not rate:
        raise ValueError('Provide a positive PKR rate and capacity between 1 and 9,999.')
    if room.id:
        active = Booking.query.filter(Booking.room_id == room.id, Booking.check_out_date > today(),
                                      Booking.status.in_(['pending', 'confirmed']))
        if state != 'available' and active.first():
            raise ValueError('Resolve current and future reservations before taking this room offline.')
        if active.filter(Booking.guests_count > capacity).first():
            raise ValueError('An existing reservation needs more capacity.')
    room.name, room.room_type, room.status = name, category, state
    room.max_guests, room.price_per_night, room.currency = capacity, rate, 'PKR'
    room.room_size = size or None
    room.description = form.get('description', '').strip()
    room.set_amenities_list([a.strip() for a in form.get('amenities', '').split(',') if a.strip()])


@admin_dashboard.route('/rooms/new', methods=['GET', 'POST'])
@admin_dashboard.route('/rooms/<int:room_id>/edit', methods=['GET', 'POST'])
def edit_room(room_id=None):
    query = Room.query.filter_by(id=room_id)
    if request.method == 'POST':
        query = query.with_for_update()
    room = query.first_or_404() if room_id else Room(status='available', max_guests=2)
    error = None
    if request.method == 'POST':
        try:
            if room.id and request.form.get('version') != str(room.updated_at):
                raise ValueError('Another admin changed this room. Reload before saving.')
            validate_room(room, request.form)
        except ValueError as exc:
            error = str(exc)
        else:
            db.session.add(room)
            db.session.commit()
            current_app.logger.info('Admin %s saved room %s', current_user.id, room.id)
            flash('Room saved.', 'success')
            return redirect(url_for('admin_dashboard.rooms'), 303)
    return render_template('admin/edit.html', room=room, types=TYPES, states=ROOM_STATES,
                           error=error), 400 if error else 200


@admin_dashboard.get('/bookings')
def bookings():
    query = booking_query().join(User).join(Room, Booking.room_id == Room.id)
    state = request.args.get('status')
    if state in BOOKING_STATES:
        query = query.filter(Booking.status == state)
    term = request.args.get('q', '').strip()
    if term:
        matches = [field.icontains(term, autoescape=True) for field in
                   (User.username, User.email, User.first_name, User.last_name, Room.name)]
        if term.isascii() and term.isdigit() and len(term) <= 10:
            matches.append(Booking.id == int(term))
        query = query.filter(or_(*matches))
    page = query.order_by(Booking.id.desc()).paginate(per_page=20)
    return render_template('admin/bookings.html', page=page, states=BOOKING_STATES)


@admin_dashboard.post('/bookings/<int:booking_id>')
def decide(booking_id):
    item = Booking.query.filter_by(id=booking_id).with_for_update().first_or_404()
    action = request.form.get('action')
    reason = request.form.get('reason', '').strip()
    if action == 'approve' and item.status == 'pending' and item.check_in_date >= today():
        if not item.room.is_available() or item.guests_count > item.room.max_guests:
            abort(409, 'The room cannot accommodate this reservation.')
        item.status = 'confirmed'
    elif action == 'reject' and item.status == 'pending':
        if not reason or len(reason) > 500:
            abort(400, 'Provide a rejection reason of up to 500 characters.')
        item.status, item.rejection_reason = 'rejected', reason
    elif action == 'cancel' and item.status == 'confirmed' and item.can_cancel():
        item.status = 'cancelled'
    else:
        abort(409, 'This action is no longer available. Refresh the bookings list.')
    db.session.commit()
    current_app.logger.info('Admin %s changed booking %s to %s', current_user.id, item.id, item.status)
    flash(f'Booking #{item.id} {item.status}.', 'success')
    return redirect(url_for('admin_dashboard.bookings'), 303)
