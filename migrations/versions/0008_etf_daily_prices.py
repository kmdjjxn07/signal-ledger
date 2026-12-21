"""etf_daily_prices: KRX 공식 ETF 일별 값(append-only, 정정은 새 행)

Revision ID: 0008
Revises: 0007
"""
import sqlalchemy as sa
from alembic import op

revision = "0008"
down_revision = "0007"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "etf_daily_prices",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("code", sa.String(length=12), nullable=False),
        sa.Column("trading_date", sa.Date(), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("close", sa.BigInteger(), nullable=False),
        sa.Column("nav_x100", sa.BigInteger(), nullable=False),
        sa.Column("index_name", sa.String(length=200), nullable=True),
        sa.Column("index_value_x100", sa.BigInteger(), nullable=True),
        sa.Column("volume", sa.BigInteger(), nullable=True),
        sa.Column("trading_value", sa.BigInteger(), nullable=True),
        sa.Column("market_cap", sa.BigInteger(), nullable=True),
        sa.Column("net_assets", sa.BigInteger(), nullable=True),
        sa.Column("listed_shares", sa.BigInteger(), nullable=True),
        sa.Column("provider", sa.String(length=50), nullable=False),
        sa.Column("source_url", sa.Text(), nullable=True),
        sa.Column("raw_sha256", sa.String(length=64), nullable=False),
        sa.Column("fetched_at", sa.DateTime(), nullable=False),
        sa.Column("supersedes_id", sa.Integer(), sa.ForeignKey("etf_daily_prices.id"), nullable=True),
        sa.UniqueConstraint("code", "trading_date", "raw_sha256", name="uq_etf_daily_content"),
    )
    op.create_index("ix_etf_daily_prices_code", "etf_daily_prices", ["code"])
    op.create_index("ix_etf_daily_prices_trading_date", "etf_daily_prices", ["trading_date"])


def downgrade() -> None:
    op.drop_index("ix_etf_daily_prices_trading_date", table_name="etf_daily_prices")
    op.drop_index("ix_etf_daily_prices_code", table_name="etf_daily_prices")
    op.drop_table("etf_daily_prices")
