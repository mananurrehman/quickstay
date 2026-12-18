"""Shared throttling, short-lived registration challenges and admin history."""
from alembic import op
import sqlalchemy as sa

revision = 'd701c5821a35'
down_revision = 'ce840a107b13'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table('request_limits',
        sa.Column('key', sa.String(64), primary_key=True),
        sa.Column('expires', sa.BigInteger(), nullable=False, index=True),
        sa.Column('hits', sa.Integer(), nullable=False))
    op.create_table('pending_registrations',
        sa.Column('token', sa.String(64), primary_key=True),
        sa.Column('digest', sa.String(64), nullable=False),
        sa.Column('expires', sa.DateTime(), nullable=False, index=True),
        sa.Column('sent', sa.DateTime(), nullable=False),
        sa.Column('attempts', sa.Integer(), nullable=False),
        sa.Column('details', sa.JSON(), nullable=False))
    op.create_table('admin_events',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('actor_id', sa.Integer()),
        sa.Column('action', sa.String(64), nullable=False),
        sa.Column('target', sa.String(32), nullable=False),
        sa.Column('target_id', sa.Integer()),
        sa.Column('created_at', sa.DateTime(), nullable=False))


def downgrade():
    op.drop_table('admin_events')
    op.drop_table('pending_registrations')
    op.drop_table('request_limits')
