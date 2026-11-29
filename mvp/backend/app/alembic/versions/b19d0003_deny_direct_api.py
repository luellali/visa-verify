"""Deny direct Data API access until explicit user policies are installed.

The backend database owner can still access rows and must enforce ownership.
Revision ID: b19d0003
Revises: b19d0002
"""
from alembic import op

revision = "b19d0003"
down_revision = "b19d0002"
branch_labels = None
depends_on = None

TABLES = ("user", "item", "visaapplication", "visamessage", "visafact", "visaissue", "visaclarification", "visadocument", "visaexportsnapshot", "visaparsejob")


def upgrade():
    for table in TABLES:
        op.execute(f'ALTER TABLE "{table}" ENABLE ROW LEVEL SECURITY')


def downgrade():
    for table in TABLES:
        op.execute(f'ALTER TABLE "{table}" DISABLE ROW LEVEL SECURITY')
