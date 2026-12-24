"""ETF 검증 숫자 계산(괴리율·추적오차·유동성). 합성 자료 — 실제 KRX 값이 아님."""
import hashlib
from datetime import date

from app.models import EtfDailyPrice
from app.services import etf_metrics as em

AS_OF = date(2026, 12, 22)


def _add(db, d, close, nav, idx, value=2_000_000_000, assets=100_000_000_000, code="069500", tag=""):
    raw = hashlib.sha256(f"{code}{d}{close}{nav}{idx}{tag}".encode()).hexdigest()
    r = EtfDailyPrice(code=code, trading_date=d, name="합성ETF", close=close, nav_x100=nav, index_value_x100=idx,
                      trading_value=value, net_assets=assets, provider="test", raw_sha256=raw)
    db.add(r)
    db.flush()
    return r


def _fill(db, n, *, premium_bp=10, drift=0):
    days = em.last_trading_days(db, AS_OF, n)
    for i, d in enumerate(days):
        nav = 3_500_000 + i * 1_000            # NAV 35,000.00원부터
        idx = 35_000_000 + i * 10_000 + (drift if i % 2 else -drift)
        close = round(nav / 100 * (1 + premium_bp / 10_000))
        _add(db, d, close, nav, idx)
    return days


def test_window_uses_confirmed_trading_days_only(calendar_2026):
    days = em.last_trading_days(calendar_2026, date(2026, 12, 28), 3)
    assert days == [date(2026, 12, 23), date(2026, 12, 24), date(2026, 12, 28)]  # 12/25 휴장·주말 제외
    assert em.last_trading_days(calendar_2026, date(2028, 1, 5), 3) is None  # 미등록 연도는 추측하지 않음


def test_metrics_pass_with_full_data(calendar_2026):
    db = calendar_2026
    _fill(db, em.TRACKING_DAYS + 1)
    out = em.numeric_checks(db, "069500", AS_OF, overseas=False)
    assert out["E2"]["result"] == "pass" and 0.09 < out["E2"]["avg_abs_pct"] < 0.11
    assert out["E3"]["result"] == "pass" and out["E3"]["tracking_error_pctp"] < 2
    assert out["E4"]["result"] == "pass" and out["E4"]["avg_trading_value"] == 2_000_000_000
    assert em.numeric_checks(db, "069500", AS_OF, overseas=None)["E2"]["result"] == "insufficient"


def test_metrics_fail_on_large_premium_and_tracking(calendar_2026):
    db = calendar_2026
    _fill(db, em.TRACKING_DAYS + 1, premium_bp=80, drift=200_000)
    out = em.numeric_checks(db, "069500", AS_OF, overseas=False)
    assert out["E2"]["result"] == "fail"
    assert em.numeric_checks(db, "069500", AS_OF, overseas=True)["E2"]["result"] == "pass"  # 해외형 1.0% 기준
    assert out["E3"]["result"] == "fail"


def test_missing_day_is_insufficient_not_filled(calendar_2026):
    db = calendar_2026
    days = _fill(db, em.PREMIUM_DAYS)
    db.query(EtfDailyPrice).filter(EtfDailyPrice.trading_date == days[5]).delete()
    out = em.numeric_checks(db, "069500", AS_OF, overseas=False)
    assert out["E2"]["result"] == "insufficient" and days[5].isoformat() in out["E2"]["reason"]
    assert out["E3"]["result"] == "insufficient"  # 60거래일 자료 없음
    assert out["E4"]["result"] == "insufficient"


def test_corrected_row_wins(calendar_2026):
    db = calendar_2026
    days = _fill(db, em.PREMIUM_DAYS)
    last = db.query(EtfDailyPrice).filter(EtfDailyPrice.trading_date == days[-1]).one()
    fixed = _add(db, days[-1], last.close, last.nav_x100, last.index_value_x100, assets=40_000_000_000, tag="정정")
    fixed.supersedes_id = last.id
    q = em.liquidity(db, "069500", AS_OF)
    assert q["net_assets"] == 40_000_000_000
    assert em.numeric_checks(db, "069500", AS_OF, overseas=False)["E4"]["result"] == "fail"  # 순자산 500억 미만
