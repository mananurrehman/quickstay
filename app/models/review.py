from app.time_utils import utc_now
from app.extensions import db

class Review(db.Model):
    __tablename__ = 'reviews'

    # Primary Key
    id = db.Column(db.Integer, primary_key=True)

    # Foreign Keys
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    room_id = db.Column(db.Integer, db.ForeignKey('rooms.id'), nullable=False)

    __table_args__ = (db.CheckConstraint('rating BETWEEN 1 AND 5', name='valid_rating'),
                      db.UniqueConstraint('booking_id', name='uq_review_booking'))
    # Historical reviews have no verified booking.
    booking_id = db.Column(db.Integer, db.ForeignKey('bookings.id', name='fk_review_booking'))
    booking = db.relationship('Booking', backref=db.backref('review', uselist=False))
    hidden = db.Column(db.Boolean, nullable=False, default=False, server_default=db.false())

    # Review Content
    rating = db.Column(db.Integer, nullable=False)  # 1-5
    comment = db.Column(db.Text, nullable=True)

    # Timestamps
    created_at = db.Column(db.DateTime, default=utc_now, nullable=False)

    # --- Validation ---

    def validate_rating(self):
        """Ensure rating is between 1 and 5"""
        try:
            if self.rating < 1 or self.rating > 5:
                return False, "Rating must be between 1 and 5"
            return True, "Valid rating"
        except Exception as e:
            return False, f"Rating validation error: {str(e)}"

    # --- Representation ---
    def __repr__(self):
        return f'<Review Room:{self.room_id} Rating:{self.rating}>'