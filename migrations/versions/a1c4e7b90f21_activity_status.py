"""activity status: done, skipped or unsuitable

Revision ID: a1c4e7b90f21
Revises: dd25c811d141
Create Date: 2026-12-24 15:00:00

Additive only: existing rows keep working because the new column defaults to "done" (what every old row meant).
"""
from alembic import op
import sqlalchemy as sa

revision = "a1c4e7b90f21"
down_revision = "dd25c811d141"
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table("activity_completion_records") as batch:
        batch.add_column(sa.Column("status", sa.String(length=12), nullable=False, server_default="done"))


def downgrade():
    with op.batch_alter_table("activity_completion_records") as batch:
        batch.drop_column("status")
