"""experiments.cost_model: 거래비용 계산 방식(실제 수수료·세금 고정)

Revision ID: 0006
Revises: 0005
"""
import sqlalchemy as sa
from alembic import op

revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("experiments") as b:
        b.add_column(sa.Column("cost_model", sa.String(length=30), nullable=False, server_default="flat-bps-v1"))


def downgrade() -> None:
    with op.batch_alter_table("experiments") as b:
        b.drop_column("cost_model")
