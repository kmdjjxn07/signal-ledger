"""hypotheses: ETF 가설(ETF 검증 판·ETF 공식 종가 연결)

- 기업 가설은 그대로 research_version_id·base_price_id(official_prices)를 쓴다.
- ETF 가설은 etf_research_version_id(etf_research_versions)·base_etf_price_id(etf_daily_prices)를 쓴다.
  그래서 기존 두 칸은 비어 있어도 되게 바꾼다(기존 행의 값은 그대로).
- 판정 사건도 ETF 종가 행을 가리키는 etf_price_id 칸을 더한다.

Revision ID: 0010
Revises: 0009
"""
import sqlalchemy as sa
from alembic import op

revision = "0010"
down_revision = "0009"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("hypotheses") as b:
        b.alter_column("research_version_id", existing_type=sa.Integer(), nullable=True)
        b.alter_column("base_price_id", existing_type=sa.Integer(), nullable=True)
        b.add_column(sa.Column("etf_research_version_id", sa.Integer(), nullable=True))
        b.add_column(sa.Column("base_etf_price_id", sa.Integer(), nullable=True))
        b.create_foreign_key("fk_hypotheses_etf_research_version_id", "etf_research_versions",
                             ["etf_research_version_id"], ["id"])
        b.create_foreign_key("fk_hypotheses_base_etf_price_id", "etf_daily_prices", ["base_etf_price_id"], ["id"])
    with op.batch_alter_table("hypothesis_evaluations") as b:
        b.add_column(sa.Column("etf_price_id", sa.Integer(), nullable=True))
        b.create_foreign_key("fk_hypothesis_evaluations_etf_price_id", "etf_daily_prices", ["etf_price_id"], ["id"])


def downgrade() -> None:
    with op.batch_alter_table("hypothesis_evaluations") as b:
        b.drop_constraint("fk_hypothesis_evaluations_etf_price_id", type_="foreignkey")
        b.drop_column("etf_price_id")
    with op.batch_alter_table("hypotheses") as b:
        b.drop_constraint("fk_hypotheses_base_etf_price_id", type_="foreignkey")
        b.drop_constraint("fk_hypotheses_etf_research_version_id", type_="foreignkey")
        b.drop_column("base_etf_price_id")
        b.drop_column("etf_research_version_id")
        b.alter_column("base_price_id", existing_type=sa.Integer(), nullable=False)
        b.alter_column("research_version_id", existing_type=sa.Integer(), nullable=False)
