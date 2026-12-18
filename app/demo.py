import click
from flask.cli import with_appcontext

from .extensions import db
from .models import Room


@click.command('seed-rooms')
@with_appcontext
def seed_rooms():
    """Load sample rooms into an empty development database."""
    if Room.query.first():
        raise click.ClickException('Inventory already exists. No changes made.')
    for name, category, guests, rate, amenities, image in [
        ('Courtyard Queen', 'Standard', 2, 8500, 'Wi-Fi,Desk,Queen bed', 'courtyard'),
        ('Garden Terrace', 'Deluxe', 3, 14500, 'Wi-Fi,Terrace,King bed', 'garden'),
        ('Family Loft', 'Family', 5, 22500, 'Wi-Fi,Kitchenette,Two bedrooms', 'loft'),
    ]:
        db.session.add(Room(image=f'demo/{image}.jpg', name=name, room_type=category, max_guests=guests,
                            price_per_night=rate, amenities=amenities))
    db.session.commit()
    click.echo('Created three sample rooms.')
