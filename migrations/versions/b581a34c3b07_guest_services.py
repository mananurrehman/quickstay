"""Customer access, verified reviews, contact inbox and outbound mail."""
from alembic import op
import sqlalchemy as sa

revision = 'b581a34c3b07'
down_revision = 'af911a003ec1'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column('users', sa.Column('blocked_by_admin', sa.Boolean(), nullable=False, server_default=sa.false()))
    op.add_column('users', sa.Column('session_version', sa.Integer(), nullable=False, server_default='0'))
    with op.batch_alter_table('reviews') as table:
        table.add_column(sa.Column('booking_id', sa.Integer()))
        table.add_column(sa.Column('hidden', sa.Boolean(), nullable=False, server_default=sa.false()))
        table.create_foreign_key('fk_review_booking', 'bookings', ['booking_id'], ['id'])
        table.create_unique_constraint('uq_review_booking', ['booking_id'])
        table.create_check_constraint('valid_rating', 'rating BETWEEN 1 AND 5')
    op.create_table('inquiries',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('name', sa.String(100), nullable=False),
        sa.Column('email', sa.String(120), nullable=False),
        sa.Column('subject', sa.String(160), nullable=False),
        sa.Column('message', sa.Text(), nullable=False),
        sa.Column('reply', sa.Text()),
        sa.Column('closed', sa.Boolean(), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=False))
    op.create_table('outbox',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('recipient', sa.String(254), nullable=False),
        sa.Column('subject', sa.String(255), nullable=False),
        sa.Column('body', sa.Text(), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=False))


def downgrade():
    op.drop_table('outbox')
    op.drop_table('inquiries')
    with op.batch_alter_table('reviews') as table:
        table.drop_constraint('valid_rating', type_='check')
        table.drop_constraint('uq_review_booking', type_='unique')
        table.drop_constraint('fk_review_booking', type_='foreignkey')
        table.drop_column('booking_id')
        table.drop_column('hidden')
    op.drop_column('users', 'session_version')
    op.drop_column('users', 'blocked_by_admin')
