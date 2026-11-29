"""Record issue lifecycle transitions.

Revision ID: b19d0007
Revises: b19d0006
"""
from alembic import op
import sqlalchemy as sa

revision = "b19d0007"
down_revision = "b19d0006"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "visaissueevent",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("issue_id", sa.Uuid(), sa.ForeignKey("visaissue.id", ondelete="CASCADE"), nullable=False),
        sa.Column("actor_type", sa.String(20), nullable=False),
        sa.Column("action", sa.String(50), nullable=False),
        sa.Column("previous_status", sa.String(32)),
        sa.Column("new_status", sa.String(32), nullable=False),
        sa.Column("reason", sa.String(500)),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_index("ix_visaissueevent_issue_id", "visaissueevent", ["issue_id"])
    op.execute('ALTER TABLE "visaissueevent" ENABLE ROW LEVEL SECURITY')


def downgrade():
    op.drop_table("visaissueevent")
