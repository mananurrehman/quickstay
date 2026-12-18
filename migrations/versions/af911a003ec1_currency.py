"""Keep the original currency of existing rates and agreed booking totals."""
import sqlalchemy as sa
from alembic import op

revision = 'af911a003ec1'
down_revision = 'f17be20586aa'
branch_labels = None
depends_on = None


def upgrade():
    for table in ('rooms', 'bookings'):
        op.add_column(table, sa.Column('currency', sa.String(3), server_default='USD', nullable=False))
        with op.batch_alter_table(table) as batch:
            batch.alter_column('currency', server_default=None, existing_type=sa.String(3))
            batch.create_check_constraint(f'{table}_currency', "currency IN ('PKR', 'USD')")


def downgrade():
    for table in ('bookings', 'rooms'):
        if op.get_bind().scalar(sa.text(f"SELECT count(*) FROM {table} WHERE currency <> 'USD'")):
            raise RuntimeError('Downgrade would lose PKR currency information. Restore a pre-upgrade backup.')
    for table in ('bookings', 'rooms'):
        with op.batch_alter_table(table) as batch:
            batch.drop_constraint(f'{table}_currency', type_='check')
            batch.drop_column('currency')
