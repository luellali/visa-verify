"""Distinguish local and Supabase user identities.

Revision ID: b19d0004
Revises: b19d0003
"""
from alembic import op
import sqlalchemy as sa

revision = "b19d0004"
down_revision = "b19d0003"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("user", sa.Column("auth_provider", sa.String(20), nullable=False, server_default="local"))
    op.alter_column("user", "auth_provider", server_default=None)


def downgrade():
    op.drop_column("user", "auth_provider")
