"""Link supplementary documents to issues without asserting verification.

Revision ID: b19d0009
Revises: b19d0008
"""

import sqlalchemy as sa
from alembic import op

revision = "b19d0009"
down_revision = "b19d0008"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "visaissuedocument",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column(
            "issue_id",
            sa.Uuid(),
            sa.ForeignKey("visaissue.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "document_id",
            sa.Uuid(),
            sa.ForeignKey("visadocument.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.UniqueConstraint(
            "issue_id", "document_id", name="uq_visaissuedocument_pair"
        ),
    )
    op.create_index("ix_visaissuedocument_issue_id", "visaissuedocument", ["issue_id"])
    op.create_index(
        "ix_visaissuedocument_document_id", "visaissuedocument", ["document_id"]
    )
    op.execute('ALTER TABLE "visaissuedocument" ENABLE ROW LEVEL SECURITY')


def downgrade():
    op.drop_table("visaissuedocument")
