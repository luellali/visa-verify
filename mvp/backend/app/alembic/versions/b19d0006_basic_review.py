"""Track basic information checks and review snapshots.

Revision ID: b19d0006
Revises: b19d0005
"""
from alembic import op
import sqlalchemy as sa

revision = "b19d0006"
down_revision = "b19d0005"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("visaissue", sa.Column("rule_key", sa.String(100), nullable=True))
    op.create_table(
        "visareviewrun",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("application_id", sa.Uuid(), sa.ForeignKey("visaapplication.id", ondelete="CASCADE"), nullable=False),
        sa.Column("input_version", sa.Integer(), nullable=False),
        sa.Column("rules_version", sa.String(50), nullable=False),
        sa.Column("scope", sa.String(255), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
    )
    op.create_index("ix_visareviewrun_application_id", "visareviewrun", ["application_id"])
    op.execute('ALTER TABLE "visareviewrun" ENABLE ROW LEVEL SECURITY')


def downgrade():
    op.drop_table("visareviewrun")
    op.drop_column("visaissue", "rule_key")
