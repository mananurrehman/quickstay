"""Shared validation for room searches and reservations."""
import re
from datetime import date, datetime
from decimal import Decimal
from zoneinfo import ZoneInfo

from flask import current_app


def today():
    return datetime.now(ZoneInfo(current_app.config['HOTEL_TIMEZONE'])).date()


def stay(fields, *, optional=False):
    guests = fields.get('guests')
    if optional and not guests:
        guests = '1'
    if not re.fullmatch(r'[1-9][0-9]{0,3}', guests or ''):
        raise ValueError('Enter a valid number of guests.')
    start, end = fields.get('check_in'), fields.get('check_out')
    if optional and not start and not end:
        return None, None, int(guests)
    try:
        start, end = date.fromisoformat(start or ''), date.fromisoformat(end or '')
    except ValueError:
        raise ValueError('Choose both check-in and check-out dates.') from None
    if start < today() or end <= start:
        raise ValueError('Choose today or later and check out after check-in.')
    return start, end, int(guests)


def price(value):
    if not value:
        return None
    if not re.fullmatch(r'[0-9]{1,10}(?:\.[0-9]{1,2})?', value):
        raise ValueError('Enter a non-negative price with up to two decimal places.')
    return Decimal(value)
