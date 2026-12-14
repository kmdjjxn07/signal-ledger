"""alerts: DART 공시 감시·AI 장중 뉴스 점검 경고

Revision ID: 0005
Revises: 0004
"""
import sqlalchemy as sa
from alembic import op

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "alerts",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("code", sa.String(length=12), nullable=False),
        sa.Column("kind", sa.String(length=20), nullable=False),
        sa.Column("severity", sa.String(length=10), nullable=False),
        sa.Column("title", sa.String(length=300), nullable=False),
        sa.Column("url", sa.String(length=1000), nullable=False),
        sa.Column("matched", sa.String(length=100), nullable=True),
        sa.Column("quote", sa.String(length=400), nullable=True),
        sa.Column("check", sa.String(length=20), nullable=False),
        sa.Column("published_date", sa.Date(), nullable=True),
        sa.Column("detected_at", sa.DateTime(), nullable=False),
        sa.Column("added_by", sa.String(length=50), nullable=False),
        sa.Column("dedupe_key", sa.String(length=120), nullable=False),
        sa.UniqueConstraint("dedupe_key", name="uq_alert_dedupe"),
    )
    op.create_index("ix_alerts_code", "alerts", ["code"])


def downgrade() -> None:
    op.drop_index("ix_alerts_code", table_name="alerts")
    op.drop_table("alerts")
