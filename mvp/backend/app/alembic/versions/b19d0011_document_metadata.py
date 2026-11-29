"""Add user-confirmed material category and subject.

Revision ID: b19d0011
Revises: b19d0010
"""

import sqlalchemy as sa
from alembic import op

revision = "b19d0011"
down_revision = "b19d0010"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "visadocument",
        sa.Column("category", sa.String(30), nullable=False, server_default="未分类"),
    )
    op.add_column(
        "visadocument",
        sa.Column("subject", sa.String(20), nullable=False, server_default="待确认"),
    )


def downgrade():
    op.drop_column("visadocument", "subject")
    op.drop_column("visadocument", "category")
