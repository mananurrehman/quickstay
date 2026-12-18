from io import BytesIO

from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas


def make_receipt(item):
    output = BytesIO()
    pdf = canvas.Canvas(output, pagesize=A4)
    pdf.setTitle(f'QuickStay reservation {item.id}')
    green = HexColor('#10594B')
    pdf.setFillColor(green)
    pdf.rect(0, 675, 596, 168, fill=1, stroke=0)
    pdf.setFillColorRGB(1, 1, 1)
    pdf.setFont('Times-Bold', 32)
    pdf.drawString(46, 761, 'QuickStay')
    pdf.setFont('Helvetica', 15)
    pdf.drawString(46, 716, 'Reservation receipt')
    pdf.drawRightString(546, 716, f'Booking #{item.id}')
    nights = (item.check_out_date - item.check_in_date).days
    fields = [
        ('Status', item.status.capitalize()),
        ('Guest', item.user.get_full_name()),
        ('Room', item.room.name),
        ('Check-in', item.check_in_date.strftime('%d %b %Y')),
        ('Check-out', item.check_out_date.strftime('%d %b %Y')),
        ('Guests', str(item.guests_count)),
        ('Nights', str(nights)),
        ('Rate per night', f'{item.currency} {item.total_price / nights:,.2f}'),
    ]
    for i, (label, text) in enumerate(fields):
        y = 618 - 48 * i
        pdf.setFillColor(green)
        pdf.setFont('Helvetica', 12)
        pdf.drawString(46, y, label)
        pdf.setFillColor(HexColor('#142F28'))
        pdf.setFont('Helvetica-Bold', 13)
        while pdf.stringWidth(text) > 330:
            text = text[:-4] + '...'
        pdf.drawRightString(546, y, text)
        pdf.setStrokeColor(HexColor('#DAE3DC'))
        pdf.line(46, y - 16, 546, y - 16)
    pdf.setFillColor(green)
    pdf.setFont('Helvetica-Bold', 17)
    pdf.drawString(46, 210, 'Booking total')
    pdf.drawRightString(546, 210, f'{item.currency} {item.total_price:,.2f}')
    pdf.setFont('Helvetica', 11)
    pdf.drawString(46, 112, 'This receipt records a reservation. No online payment was collected.')
    pdf.drawString(46, 90, 'Visit My bookings to check the current status of your stay.')
    pdf.save()
    output.seek(0)
    return output
