"""Persist versioned metric assessment alongside each review.

Revision ID: b19d0008
Revises: b19d0007
"""
from alembic import op
import sqlalchemy as sa

revision = "b19d0008"
down_revision = "b19d0007"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("visareviewrun", sa.Column("metrics_json", sa.Text(), nullable=True))


def downgrade():
    op.drop_column("visareviewrun", "metrics_json")
