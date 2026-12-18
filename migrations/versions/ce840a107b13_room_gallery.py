"""Add optional room gallery photos."""
import sqlalchemy as sa
from alembic import op

revision = 'ce840a107b13'
down_revision = 'b581a34c3b07'
branch_labels = None
depends_on = None


def upgrade():
    op.add_column('rooms', sa.Column('gallery', sa.JSON()))


def downgrade():
    op.drop_column('rooms', 'gallery')
