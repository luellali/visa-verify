"""Persist Docling parse jobs and results.

Revision ID: b19d0002
Revises: b19d0001
"""
from alembic import op
import sqlalchemy as sa

revision = "b19d0002"
down_revision = "b19d0001"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "visaparsejob",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("document_id", sa.Uuid(), sa.ForeignKey("visadocument.id", ondelete="CASCADE"), nullable=False),
        sa.Column("status", sa.String(32), nullable=False),
        sa.Column("remote_task_id", sa.String(255)),
        sa.Column("result_json", sa.String()),
        sa.Column("error_code", sa.String(100)),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
    )
    op.create_index("ix_visaparsejob_document_id", "visaparsejob", ["document_id"])


def downgrade():
    op.drop_table("visaparsejob")
