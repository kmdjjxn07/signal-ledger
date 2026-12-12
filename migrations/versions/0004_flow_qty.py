"""investor_flows: net_qty(주) 추가, net_value_krw nullable, note 추가 (KIS 수급)

Revision ID: 0004
Revises: 0003
"""
import sqlalchemy as sa
from alembic import op

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("investor_flows") as batch:
        batch.add_column(sa.Column("net_qty", sa.BigInteger(), nullable=True))
        batch.add_column(sa.Column("note", sa.String(length=200), nullable=True))
        batch.alter_column("net_value_krw", existing_type=sa.BigInteger(), nullable=True)


def downgrade() -> None:
    with op.batch_alter_table("investor_flows") as batch:
        batch.alter_column("net_value_krw", existing_type=sa.BigInteger(), nullable=False)
        batch.drop_column("note")
        batch.drop_column("net_qty")
