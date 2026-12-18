"""Replace legacy codes and protect room inventory."""
from alembic import op
import sqlalchemy as sa

revision = 'f17be20586aa'
down_revision = '7d277183a6d4'
branch_labels = None
depends_on = None


def upgrade():
    op.execute('UPDATE users SET otp_expires_at = NULL')
    with op.batch_alter_table('users') as users:
        users.drop_column('otp_code')
        users.add_column(sa.Column('reset_token', sa.String(64)))
        users.add_column(sa.Column('otp_digest', sa.String(64)))
        users.add_column(sa.Column('otp_attempts', sa.Integer()))
        users.create_unique_constraint('uq_reset_token', ['reset_token'])
    with op.batch_alter_table('rooms') as rooms:
        rooms.alter_column('price_per_night', type_=sa.Numeric(12, 2), existing_type=sa.Float())
        rooms.create_check_constraint('valid_inventory', 'price_per_night >= 0 AND max_guests > 0')
    with op.batch_alter_table('bookings') as bookings:
        bookings.alter_column('total_price', type_=sa.Numeric(20, 2), existing_type=sa.Float())
        bookings.create_check_constraint('valid_stay',
                                         'check_out_date > check_in_date AND guests_count > 0 AND total_price >= 0')
        bookings.create_index('ix_booking_history', ['user_id', 'created_at'])
    if op.get_bind().dialect.name == 'postgresql':
        op.execute('CREATE EXTENSION IF NOT EXISTS btree_gist')
        op.execute("""
            ALTER TABLE bookings ADD CONSTRAINT no_overlapping_stays
            EXCLUDE USING gist (room_id WITH =, daterange(check_in_date, check_out_date, '[)') WITH &&)
            WHERE (status IN ('pending', 'confirmed'))
        """)


def downgrade():
    if op.get_bind().dialect.name == 'postgresql':
        op.drop_constraint('no_overlapping_stays', 'bookings')
    with op.batch_alter_table('bookings') as bookings:
        bookings.drop_index('ix_booking_history')
        bookings.drop_constraint('valid_stay', type_='check')
        bookings.alter_column('total_price', type_=sa.Float(), existing_type=sa.Numeric(20, 2))
    with op.batch_alter_table('rooms') as rooms:
        rooms.drop_constraint('valid_inventory', type_='check')
        rooms.alter_column('price_per_night', type_=sa.Float(), existing_type=sa.Numeric(12, 2))
    op.execute('UPDATE users SET otp_expires_at = NULL')
    with op.batch_alter_table('users') as users:
        users.drop_constraint('uq_reset_token', type_='unique')
        for name in ('reset_token', 'otp_digest', 'otp_attempts'):
            users.drop_column(name)
        users.add_column(sa.Column('otp_code', sa.String(6)))
