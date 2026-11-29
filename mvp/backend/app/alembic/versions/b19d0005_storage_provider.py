"""Track the storage provider for each original file.

Revision ID: b19d0005
Revises: b19d0004
"""
from alembic import op
import sqlalchemy as sa

revision = "b19d0005"
down_revision = "b19d0004"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("visadocument", sa.Column("storage_backend", sa.String(20), nullable=False, server_default="local"))
    op.alter_column("visadocument", "storage_backend", server_default=None)


def downgrade():
    op.drop_column("visadocument", "storage_backend")
