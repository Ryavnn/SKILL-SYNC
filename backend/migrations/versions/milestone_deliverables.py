"""Persist milestone deliverables separately from public uploads."""
from alembic import op
import sqlalchemy as sa
revision = 'milestone_deliverables'
down_revision = 'paper_escrow_mode'
branch_labels = None
depends_on = None

def upgrade():
    op.add_column('milestones', sa.Column('submission_notes', sa.Text(), nullable=True))
    op.add_column('milestones', sa.Column('submission_links', sa.JSON(), nullable=True))
    op.create_table('milestone_attachments',
        sa.Column('id', sa.UUID(), primary_key=True),
        sa.Column('milestone_id', sa.UUID(), sa.ForeignKey('milestones.id'), nullable=False),
        sa.Column('storage_name', sa.String(100), nullable=False, unique=True),
        sa.Column('name', sa.String(255), nullable=False),
        sa.Column('size', sa.Integer(), nullable=False),
        sa.Column('content_type', sa.String(120), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=False))
    op.create_index('ix_milestone_attachments_milestone_id', 'milestone_attachments', ['milestone_id'])

def downgrade():
    op.drop_table('milestone_attachments')
    op.drop_column('milestones', 'submission_links')
    op.drop_column('milestones', 'submission_notes')
