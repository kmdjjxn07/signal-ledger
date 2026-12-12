"""provenance: sources.added_by, hypotheses.issued_by (소유자/AI 구분)

Revision ID: 0003
Revises: 0002
"""
import sqlalchemy as sa
from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("sources") as batch:
        batch.add_column(sa.Column("added_by", sa.String(length=100), nullable=True))
    with op.batch_alter_table("hypotheses") as batch:
        batch.add_column(sa.Column("issued_by", sa.String(length=100), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("hypotheses") as batch:
        batch.drop_column("issued_by")
    with op.batch_alter_table("sources") as batch:
        batch.drop_column("added_by")
