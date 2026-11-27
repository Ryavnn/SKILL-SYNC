"""Persist paper-money provenance without rewriting existing transactions."""
from alembic import op
import sqlalchemy as sa
revision = 'paper_escrow_mode'
down_revision = 'add_payments_table'
branch_labels = None
depends_on = None

def upgrade():
    op.add_column('payments', sa.Column('is_demo', sa.Boolean(), nullable=False, server_default=sa.false()))
    op.add_column('escrow_transactions', sa.Column('is_demo', sa.Boolean(), nullable=False, server_default=sa.false()))

def downgrade():
    op.drop_column('escrow_transactions', 'is_demo')
    op.drop_column('payments', 'is_demo')
