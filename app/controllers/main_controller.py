from app.models import Room, Booking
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
    return render_template('main/home.html', rooms=featured)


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
    try:
        if request.method == 'POST':
            name = request.form.get('name', '').strip()
            email = request.form.get('email', '').strip()
            subject = request.form.get('subject', '').strip()
            message = request.form.get('message', '').strip()

            # Validation
            if not all([name, email, subject, message]):
                flash('Please fill in all fields.', 'error')
                return render_template('main/contact.html')

            # TODO: Send email in later phase
            flash('Your message has been sent successfully!', 'success')
            return redirect(url_for('main.contact'))

        return render_template('main/contact.html')

    except Exception as e:
        abort(500)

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
    return render_template('main/rooms.html', rooms=query.order_by(Room.id).all(),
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