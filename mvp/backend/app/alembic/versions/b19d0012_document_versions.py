"""Record user-adopted material versions without replacing originals.

Revision ID: b19d0012
Revises: b19d0011
"""

import sqlalchemy as sa
from alembic import op

revision = "b19d0012"
down_revision = "b19d0011"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "visadocument", sa.Column("supersedes_document_id", sa.Uuid(), nullable=True)
    )
    op.create_foreign_key(
        "fk_visadocument_previous",
        "visadocument",
        "visadocument",
        ["supersedes_document_id"],
        ["id"],
    )
    op.add_column(
        "visadocument",
        sa.Column("is_current", sa.Boolean(), nullable=False, server_default=sa.true()),
    )


def downgrade():
    op.drop_column("visadocument", "is_current")
    op.drop_constraint("fk_visadocument_previous", "visadocument", type_="foreignkey")
    op.drop_column("visadocument", "supersedes_document_id")
