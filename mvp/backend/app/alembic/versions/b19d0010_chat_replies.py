"""Associate AI replies with user messages for safe retries.

Revision ID: b19d0010
Revises: b19d0009
"""

import sqlalchemy as sa
from alembic import op

revision = "b19d0010"
down_revision = "b19d0009"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "visachatreply",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "user_message_id",
            sa.Uuid(),
            sa.ForeignKey("visamessage.id", ondelete="CASCADE"),
            nullable=False,
            unique=True,
        ),
        sa.Column(
            "assistant_message_id",
            sa.Uuid(),
            sa.ForeignKey("visamessage.id", ondelete="CASCADE"),
            nullable=False,
            unique=True,
        ),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.execute('ALTER TABLE "visachatreply" ENABLE ROW LEVEL SECURITY')


def downgrade():
    op.drop_table("visachatreply")
