"""Commit each notice with the change it describes, then attempt delivery."""
from flask import current_app
from flask_mail import Message

from app.extensions import db, mail
from app.models import Outbox


def deliver(message_id):
    row = Outbox.query.filter_by(id=message_id).with_for_update(skip_locked=True).first()
    if not row:
        return False
    try:
        mail.send(Message(row.subject, recipients=[row.recipient], body=row.body))
    except Exception:
        db.session.rollback()
        current_app.logger.warning('Mail delivery deferred for outbox item %s', message_id)
        return False
    db.session.delete(row)
    db.session.commit()
    return True


def commit_notice(recipient, subject, body):
    if not recipient:
        current_app.logger.warning('No contact inbox configured. Inquiry saved in admin.')
        db.session.commit()
        return False
    row = Outbox(recipient=recipient, subject=subject, body=body)
    db.session.add(row)
    db.session.flush()
    message_id = row.id
    db.session.commit()
    return deliver(message_id)


def booking_notice(booking, event):
    db.session.flush()
    subject = f'QuickStay booking #{booking.id} {event}'
    body = (f'Hello {booking.user.first_name},\n\n{subject}.\n'
            f'Room: {booking.room.name}\nCheck-in: {booking.check_in_date}\n'
            f'Check-out: {booking.check_out_date}\nGuests: {booking.guests_count}\n'
            f'Total: {booking.currency} {booking.total_price:,.2f}\n')
    if booking.rejection_reason:
        body += f'Reason: {booking.rejection_reason}\n'
    return commit_notice(booking.user.email, subject, body + '\nSee My bookings for your reservation history.')
