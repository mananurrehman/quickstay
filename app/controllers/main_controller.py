from datetime import timedelta
from flask import current_app
from app.extensions import db
from app.models import Room, Booking, Inquiry, Review
from app.notifications import commit_notice
from app.time_utils import utc_now
from app.utils import validate_email
from app.stays import price, stay, today
from flask import Blueprint, render_template, request, flash, redirect, url_for, abort

main = Blueprint('main', __name__)

# ==================== HOME ====================
@main.app_context_processor
def hotel_date():
    return {'hotel_today': today()}


@main.route('/')
def home():
    featured = Room.query.filter_by(status='available', currency='PKR').order_by(Room.rating.desc(), Room.id).limit(3).all()
    comments = (Review.query.join(Room).options(db.joinedload(Review.room))
                .filter(Review.hidden.is_(False), Review.booking_id.isnot(None), Review.comment != '',
                        Room.status == 'available', Room.currency == 'PKR')
                .order_by(Review.id.desc()).limit(3).all())
    return render_template('main/home.html', rooms=featured, comments=comments)


# ==================== ABOUT ====================
@main.route('/about')
def about():
    try:
        return render_template('main/about.html')
    except Exception as e:
        abort(500)

# ==================== CONTACT ====================
@main.route('/contact', methods=['GET', 'POST'])
def contact():
    if request.method == 'GET':
        return render_template('main/contact.html')
    limits = {'name': 100, 'email': 120, 'subject': 160, 'message': 4000}
    fields = {key: request.form.get(key, '').strip() for key in limits}
    fields['email'] = fields['email'].lower()
    if (any(not value or len(value) > limits[key] for key, value in fields.items())
            or not validate_email(fields['email'])[0]):
        flash('Check the email and complete all fields within their length limits.', 'danger')
        return render_template('main/contact.html'), 400
    recent = Inquiry.query.filter(Inquiry.email == fields['email'],
                                  Inquiry.created_at > utc_now() - timedelta(minutes=10))
    if recent.count() >= 3:
        flash('Please wait ten minutes before contacting us again.', 'danger')
        return render_template('main/contact.html'), 429
    inquiry = Inquiry(**fields)
    db.session.add(inquiry)
    db.session.flush()
    commit_notice(current_app.config['CONTACT_INBOX'], f'QuickStay inquiry #{inquiry.id}',
                  f'{inquiry.name} <{inquiry.email}>\n{inquiry.subject}\n\n{inquiry.message}')
    flash(f'Your inquiry was received. Reference #{inquiry.id}.', 'success')
    return redirect(url_for('main.contact'), 303)


# ==================== FAQ ====================
@main.route('/faq')
def faq():
    try:
        return render_template('main/faq.html')
    except Exception as e:
        abort(500)

# ==================== ROOMS (Public Listing) ====================
@main.route('/rooms')
def rooms():
    args = request.args
    try:
        start, end, guests = stay(args, optional=True)
        low, high = price(args.get('min_price')), price(args.get('max_price'))
        if low is not None and high is not None and low > high:
            raise ValueError('Minimum price cannot exceed maximum price.')
    except ValueError as error:
        return render_template('main/rooms.html', rooms=[], error=str(error)), 400

    query = Room.query.filter(Room.status == 'available', Room.currency == 'PKR', Room.max_guests >= guests)
    if args.getlist('room_type'):
        query = query.filter(Room.room_type.in_(args.getlist('room_type')))
    if low is not None:
        query = query.filter(Room.price_per_night >= low)
    if high is not None:
        query = query.filter(Room.price_per_night <= high)
    if start:
        query = query.filter(~Room.bookings.any(Booking.overlaps(start, end)))
    ordering = {'low': Room.price_per_night, 'high': Room.price_per_night.desc(),
                'rating': Room.rating.desc()}.get(args.get('sort'), Room.id)
    return render_template('main/rooms.html', rooms=query.order_by(ordering, Room.id).all(),
                           start=start, end=end, guests=guests)


# ==================== PRIVACY POLICY ====================
@main.route('/privacy')
def privacy():
    try:
        return render_template('extra/privacy.html')
    except Exception as e:
        abort(500)

# ==================== TERMS OF SERVICE ====================
@main.route('/terms')
def terms():
    try:
        return render_template('extra/terms.html')
    except Exception as e:
        abort(500)