"""Date-based operational reports, using the property's local calendar."""
import calendar
import csv
from datetime import date, timedelta
from io import StringIO

from flask import Response, abort, request
from app.models import Booking, Room
from app.stays import today


def parse_day(raw):
    try:
        day = date.fromisoformat(raw)
        if 2 <= day.year <= 9998:
            return day
    except ValueError:
        pass
    abort(400, 'Choose a valid calendar date.')


def activity(start, stop):
    stays = Booking.query.filter(Booking.check_in_date < stop, Booking.check_out_date > start,
                                 Booking.status.in_(['confirmed', 'pending'])).all()
    result = []
    while start < stop:
        current = [s for s in stays if s.check_in_date <= start < s.check_out_date]
        confirmed = [s for s in current if s.status == 'confirmed']
        result.append(dict(day=start, occupied=len(confirmed), pending=len(current)-len(confirmed),
                           arrivals=sum(s.check_in_date == start for s in confirmed),
                           value=sum(s.total_price / (s.check_out_date - s.check_in_date).days
                                     for s in confirmed if s.currency == 'PKR')))
        start += timedelta(days=1)
    return result


def period():
    day = parse_day(request.args['date']) if request.args.get('date') else today()
    span = request.args.get('span', 'week')
    if span == 'month':
        day = day.replace(day=1)
        length = calendar.monthrange(day.year, day.month)[1]
    elif span == 'day':
        length = 1
    else:
        span = 'week'
        length = 7
    end = day + timedelta(days=length)
    rows = activity(day, end)
    return dict(start=day, end=end-timedelta(days=1), span=span, rows=rows,
                rooms=Room.query.count(), nights=sum(r['occupied'] for r in rows),
                arrivals=sum(r['arrivals'] for r in rows), value=sum(r['value'] for r in rows))


def calendar_month():
    start = parse_day(request.args['month'] + '-01') if request.args.get('month') else today().replace(day=1)
    days = calendar.monthrange(start.year, start.month)[1]
    end = start + timedelta(days=days)
    return dict(start=start, previous=start-timedelta(days=1), following=end, rows=activity(start, end))


def summary_csv(report):
    buf = StringIO()
    writer = csv.writer(buf)
    writer.writerow(['Night', 'Confirmed rooms', 'Pending rooms', 'Arrivals', 'Stay value (PKR)'])
    for row in report['rows']:
        writer.writerow([row['day'], row['occupied'], row['pending'], row['arrivals'], f"{row['value']:.2f}"])
    return download(buf, 'occupancy')


def download(buf, name):
    return Response(buf.getvalue(), mimetype='text/csv', headers={
        'Content-Disposition': f'attachment; filename="quickstay-{name}.csv"'})


def reservations_csv(query):
    buf = StringIO()
    writer = csv.writer(buf)
    writer.writerow(['Booking ID', 'Room ID', 'Check-in', 'Check-out', 'Guests', 'Status', 'Currency', 'Total'])
    for item in query.order_by(Booking.id):
        writer.writerow([item.id, item.room_id, item.check_in_date, item.check_out_date,
                         item.guests_count, item.status, item.currency, item.total_price])
    return download(buf, 'reservations')
