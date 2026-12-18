import click
from flask import Blueprint, abort, current_app, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required
from sqlalchemy import or_

from app.extensions import db
from app.models import Booking, Room, User, Inquiry, Review, Outbox, AdminEvent
from app.security import audit
from app.notifications import booking_notice, commit_notice, deliver
from app.photos import save_photo, discard_photo
from app.stays import price, today
from . import reports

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
    if user.is_admin():
        raise click.ClickException('This account already has administrator access.')
    user.role = 'admin'
    user.session_version += 1
    user.clear_reset()
    audit('promote', 'customer', user.id, cli=True)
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
                           report=reports.period(),
                           recent=booking_query().order_by(Booking.updated_at.desc(), Booking.id.desc()).limit(6).all())


@admin_dashboard.get('/calendar')
def calendar_view():
    return render_template('admin/calendar.html', month=reports.calendar_month())


@admin_dashboard.get('/occupancy.csv')
def occupancy_csv():
    response = reports.summary_csv(reports.period())
    audit('export', 'occupancy')
    db.session.commit()
    return response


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
        added = []
        try:
            if room.id and request.form.get('version') != str(room.updated_at):
                raise ValueError('Another admin changed this room. Reload before saving.')
            old_photo = room.image
            validate_room(room, request.form)
            existing = room.gallery or []
            removed = [name for name in existing if name in request.form.getlist('remove_gallery')]
            kept = [name for name in existing if name not in removed]
            files = [upload for upload in request.files.getlist('gallery') if upload.filename]
            if len(kept) + len(files) > 5:
                raise ValueError('Choose up to five gallery photos in addition to the cover.')
            for upload in files:
                added.append(save_photo(upload))
            room.gallery = kept + added
            photo = save_photo(request.files.get('photo'))
            if photo or request.form.get('remove_photo'):
                room.image = photo or 'default_room.jpg'
        except OSError:
            for filename in added:
                discard_photo(filename)
            db.session.rollback()
            flash('Photo storage is unavailable. Your changes were not saved.', 'danger')
            return redirect(request.path, 303)
        except ValueError as exc:
            for filename in added:
                discard_photo(filename)
            db.session.rollback()
            error = str(exc)
        else:
            db.session.add(room)
            try:
                db.session.flush()
                audit('edit' if room_id else 'create', 'room', room.id)
                db.session.commit()
            except Exception:
                for filename in added:
                    discard_photo(filename)
                db.session.rollback()
                discard_photo(photo)
                raise
            for filename in removed:
                discard_photo(filename)
            if old_photo != room.image:
                discard_photo(old_photo)
            current_app.logger.info('Admin %s saved room %s', current_user.id, room.id)
            flash('Room saved.', 'success')
            return redirect(url_for('admin_dashboard.rooms'), 303)
    return render_template('admin/edit.html', room=room, types=TYPES, states=ROOM_STATES,
                           error=error), 400 if error else 200


@admin_dashboard.get('/bookings')
def bookings():
    query = booking_query().join(User).join(Room, Booking.room_id == Room.id)
    if request.args.get('night'):
        day = reports.parse_day(request.args['night'])
        query = query.filter(Booking.check_in_date <= day, Booking.check_out_date > day,
                             Booking.status.in_(['pending', 'confirmed']))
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
    if request.args.get('export') == 'csv':
        response = reports.reservations_csv(query)
        audit('export', 'bookings')
        db.session.commit()
        return response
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
    audit(action, 'booking', item.id)
    booking_notice(item, 'approved' if action == 'approve' else item.status)
    current_app.logger.info('Admin %s changed booking %s to %s', current_user.id, item.id, item.status)
    flash(f'Booking #{item.id} {item.status}.', 'success')
    return redirect(url_for('admin_dashboard.bookings'), 303)


def search(query, fields):
    term = request.args.get('q', '').strip()
    if term:
        query = query.filter(or_(*(field.icontains(term, autoescape=True) for field in fields)))
    return query


@admin_dashboard.get('/customers')
def customers():
    query = search(User.query.filter_by(role='user'), [User.username, User.first_name, User.last_name, User.email])
    state = request.args.get('status')
    if state == 'active':
        query = query.filter_by(is_active=True)
    elif state == 'blocked':
        query = query.filter_by(blocked_by_admin=True)
    elif state == 'deactivated':
        query = query.filter_by(is_active=False, blocked_by_admin=False)
    return render_template('admin/customers.html', states=('active', 'blocked', 'deactivated'),
                           page=query.order_by(User.id.desc()).paginate(per_page=20))


@admin_dashboard.post('/customers/<int:user_id>')
def customer_access(user_id):
    user = User.query.filter_by(id=user_id, role='user').with_for_update().first_or_404()
    action = request.form.get('action')
    if action == 'block' and user.is_active:
        user.blocked_by_admin = True
        user.is_active = False
    elif action == 'unblock' and user.blocked_by_admin:
        user.blocked_by_admin = False
        user.is_active = True
    else:
        abort(409, 'This account cannot be changed with that action.')
    user.session_version += 1
    user.clear_reset()
    audit(action, 'customer', user_id)
    db.session.commit()
    current_app.logger.info('Admin %s performed %s on customer %s', current_user.id, action, user_id)
    flash('Customer access updated.', 'success')
    return redirect(url_for('admin_dashboard.customers'), 303)


@admin_dashboard.get('/inquiries')
def inquiries():
    query = search(Inquiry.query, [Inquiry.name, Inquiry.email, Inquiry.subject, Inquiry.message])
    state = request.args.get('status')
    if state in ('open', 'closed'):
        query = query.filter_by(closed=state == 'closed')
    return render_template('admin/inquiries.html', states=('open', 'closed'), queued=Outbox.query.count(),
                           page=query.order_by(Inquiry.closed, Inquiry.id.desc()).paginate(per_page=15))


@admin_dashboard.post('/inquiries/<int:inquiry_id>')
def handle_inquiry(inquiry_id):
    item = Inquiry.query.filter_by(id=inquiry_id).with_for_update().first_or_404()
    action = request.form.get('action')
    if action == 'reply' and not item.closed and not item.reply:
        reply = request.form.get('reply', '').strip()
        if not reply or len(reply) > 4000:
            abort(400, 'Write a reply up to 4,000 characters.')
        item.reply, item.closed = reply, True
        audit('reply', 'inquiry', item.id)
        sent = commit_notice(item.email, f'QuickStay response to inquiry #{item.id}', reply)
        flash('Reply sent.' if sent else 'Reply saved. Retry delivery from the inbox.', 'info')
    elif action == 'close' and not item.closed:
        item.closed = True
        audit('close', 'inquiry', item.id)
        db.session.commit()
        flash('Inquiry closed.', 'success')
    else:
        abort(409)
    return redirect(url_for('admin_dashboard.inquiries'), 303)


@admin_dashboard.post('/inquiries/retry')
def retry_mail():
    ids = [row.id for row in Outbox.query.order_by(Outbox.id).limit(10)]
    audit('retry delivery', 'outbox')
    db.session.commit()
    count = sum(deliver(key) for key in ids)
    flash(f'Delivered {count} of {len(ids)} queued messages.', 'info')
    return redirect(url_for('admin_dashboard.inquiries'), 303)


@admin_dashboard.get('/reviews')
def reviews():
    query = search(Review.query.join(Room).options(db.joinedload(Review.room)),
                   [Room.name, Review.comment])
    state = request.args.get('status')
    if state in ('visible', 'hidden'):
        query = query.filter(Review.hidden == (state == 'hidden'))
    query = query.filter(Review.booking_id.isnot(None))
    return render_template('admin/reviews.html', states=('visible', 'hidden'),
                           page=query.order_by(Review.id.desc()).paginate(per_page=20))


@admin_dashboard.post('/reviews/<int:review_id>')
def moderate(review_id):
    item = Review.query.filter(Review.id == review_id, Review.booking_id.isnot(None)).with_for_update().first_or_404()
    action = request.form.get('action')
    if action not in ('hide', 'restore'):
        abort(400)
    room = Room.query.filter_by(id=item.room_id).with_for_update().one()
    audit(action, 'review', item.id)
    item.hidden = action == 'hide'
    room.update_rating()
    db.session.commit()
    flash('Review visibility updated.', 'success')
    return redirect(url_for('admin_dashboard.reviews'), 303)


@admin_dashboard.get('/audit')
def audit_log():
    query = AdminEvent.query.outerjoin(User, User.id == AdminEvent.actor_id)
    term = request.args.get('q', '').strip()
    if term:
        matches = [field.icontains(term, autoescape=True) for field in
                   (User.username, AdminEvent.action, AdminEvent.target)]
        if term.isascii() and term.isdigit() and len(term) <= 9:
            matches.append(AdminEvent.target_id == int(term))
        query = query.filter(or_(*matches))
    targets = ('room', 'booking', 'customer', 'review', 'inquiry', 'outbox', 'occupancy', 'bookings')
    if request.args.get('status') in targets:
        query = query.filter(AdminEvent.target == request.args['status'])
    page = query.order_by(AdminEvent.id.desc()).paginate(per_page=30)
    actors = {user.id: user.username for user in User.query.filter(
        User.id.in_([event.actor_id for event in page.items if event.actor_id])).all()}
    return render_template('admin/audit.html', page=page, actors=actors, states=targets)
