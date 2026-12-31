"""주간 성적표: 금요일 공식 종가·체결이 끝난 뒤 한 번만 만들고, 모의투자와 가설 검증을 따로 정리한다."""
from datetime import date, datetime

import pytest
from fastapi.testclient import TestClient

from app.jobs import fill_pending_close_orders
from app.models import JobRun, LedgerViolation, WeeklyReport
from app.paper.claude_trader import submit_decision
from app.paper.lifecycle import register
from app.services.weekly_report import maybe_generate, readiness, render_markdown, write_markdown
from tests.conftest import add_instrument, add_price

# 합성 캘린더(2026년 확인됨, 주말 휴장): 11/23(월)~11/27(금) 한 주, 직전 거래일 11/20(금)
MON_NEXT = date(2026, 11, 30)
NOW = datetime(2026, 11, 30, 0, 30)  # UTC = 11/30(월) 09:30 KST


def _pre_brief_done(db, day=MON_NEXT, status="succeeded"):
    db.add(JobRun(job_name="pre_brief", slot_key=day.isoformat(), status=status, attempts=1))
    db.flush()


@pytest.fixture()
def week(calendar_2026):
    db = calendar_2026
    add_instrument(db, "005930", "합성전자")
    add_instrument(db, "IDX:KOSPI", "코스피", market="INDEX")
    add_instrument(db, "IDX:KOSDAQ", "코스닥", market="INDEX")
    add_price(db, "IDX:KOSPI", date(2026, 11, 20), 250_000, scale=100)
    add_price(db, "IDX:KOSDAQ", date(2026, 11, 20), 80_000, scale=100)
    add_price(db, "005930", date(2026, 11, 23), 70_000)
    exp = register(db, "실험1", {"initial_capital": 1_000_000, "duration_trading_days": 10}, "owner:inbox")
    db.commit()
    # 11/24(화) Claude 판단: 50% 매수 → 그날 종가 70,000원 체결
    submit_decision(db, {"market_view": "반도체 회복 초기로 판단", "orders": [
        {"code": "005930", "side": "buy", "weight_bp": 5000, "reason": "업황 회복"}]}, datetime(2026, 11, 24, 5, 40))
    add_price(db, "005930", date(2026, 11, 24), 70_000)
    db.commit()
    fill_pending_close_orders(db, datetime(2026, 11, 24, 23, 0))
    db.commit()
    return db, exp


def test_waits_until_friday_close_published_and_pre_brief_done(week):
    db, _ = week
    assert readiness(db, NOW)[1].endswith("KRX 공식 종가 미발표")
    add_price(db, "IDX:KOSPI", date(2026, 11, 27), 255_000, scale=100)
    add_price(db, "IDX:KOSDAQ", date(2026, 11, 27), 78_000, scale=100)
    add_price(db, "005930", date(2026, 11, 27), 77_000)
    assert "개장 전 작업" in readiness(db, NOW)[1]
    _pre_brief_done(db)
    assert readiness(db, NOW) == (date(2026, 11, 23), "ok")


def test_report_separates_paper_and_hypotheses_and_is_written_once(week, tmp_path):
    db, exp = week
    add_price(db, "IDX:KOSPI", date(2026, 11, 27), 255_000, scale=100)
    add_price(db, "IDX:KOSDAQ", date(2026, 11, 27), 78_000, scale=100)
    add_price(db, "005930", date(2026, 11, 27), 77_000)
    _pre_brief_done(db)
    res = maybe_generate(db, NOW)
    db.commit()
    assert res == {"result": "created", "week_id": "2026-W48"}
    r = db.query(WeeklyReport).one()
    c = r.content
    assert c["period"]["first_trading_day"] == "2026-11-23" and c["period"]["last_trading_day"] == "2026-11-27"
    assert {m["name"]: m["week_change_pct"] for m in c["market"]} == {"코스피": "2.00", "코스닥": "-2.50"}
    e = c["paper"]["experiments"][0]
    assert e["id"] == exp.id and e["executor"] == "Claude 직접 운용" and e["nav_start"] == 1_000_000
    qty = 500_000 // 70_000  # 7주
    assert e["holdings"][0]["code"] == "005930" and e["fills_week"] == 1 and e["decisions_week"] == 1
    assert e["nav_end"] == 1_000_000 - qty * 70_000 - e["cost_week"] + qty * 77_000
    assert e["total_return_pct"] == e["week_return_pct"] and e["total_return_pct"].startswith("4.")
    assert e["benchmark_total_pct"] is None  # 시작 전날(11/23) 지수 종가 없음 → 추측하지 않음
    assert e["trading_days_left"] is not None and e["last_view"].startswith("반도체")
    assert "77000" not in str(c) and "77,000" not in str(c)  # 개별 종목 종가는 적지 않음
    assert c["hypotheses"]["judged"] == [] and c["hypotheses"]["cumulative"]["short"]["sample"] == 0
    # 두 번째 실행은 만들지 않음
    assert maybe_generate(db, NOW) == {"result": "skipped", "reason": "이미 있음"}
    with pytest.raises(LedgerViolation):
        r.content = {}
        db.flush()
    db.rollback()
    md = render_markdown(db.query(WeeklyReport).one().content)
    assert "모의투자 성적" in md and "가설 검증 결과" in md and "2026년 11월 23일~27일 주간" in md
    out = tmp_path / "weekly"
    assert write_markdown(db, out) == ["2026-W48.md"]
    (out / "2026-W48.md").write_text("손대지 않음", encoding="utf-8")
    assert write_markdown(db, out) == [] and (out / "2026-W48.md").read_text(encoding="utf-8") == "손대지 않음"


def test_waits_for_pending_close_fill(week):
    db, _ = week
    add_price(db, "IDX:KOSPI", date(2026, 11, 27), 255_000, scale=100)
    _pre_brief_done(db)
    submit_decision(db, {"market_view": "추가 매수 판단(실적 개선 확인)", "orders": [
        {"code": "005930", "side": "buy", "weight_bp": 1000, "reason": "추가"}]}, datetime(2026, 11, 27, 5, 40))
    db.commit()
    assert "체결 대기" in readiness(db, NOW)[1]


def test_unpriced_holding_is_not_guessed(week):
    db, _ = week
    add_price(db, "IDX:KOSPI", date(2026, 11, 27), 255_000, scale=100)
    _pre_brief_done(db)  # 005930의 11/27 종가 없음(거래정지 가정)
    maybe_generate(db, NOW)
    e = db.query(WeeklyReport).one().content["paper"]["experiments"][0]
    assert e["nav_end"] is None and e["total_return_pct"] is None and e["unpriced"] == ["005930"]


def test_reports_pages_and_notification(week, monkeypatch):
    db, _ = week
    monkeypatch.setenv("GITHUB_REPOSITORY", "kmdjjxn07/signal-ledger")
    from app.notify import collect
    collect(db)  # 알림 시작 위치
    add_price(db, "IDX:KOSPI", date(2026, 11, 27), 255_000, scale=100)
    add_price(db, "005930", date(2026, 11, 27), 77_000)
    _pre_brief_done(db)
    maybe_generate(db, NOW)
    db.commit()
    lines = collect(db)
    assert any("주간 성적표 발행" in ln and "reports/2026-W48/" in ln for ln in lines)
    from app.main import create_static_app
    c = TestClient(create_static_app())
    lst = c.get("/reports")
    assert lst.status_code == 200 and "2026년 11월 23일~27일 주간" in lst.text
    d = c.get("/reports/2026-W48")
    assert d.status_code == 200 and "모의투자 성적" in d.text and "가설 검증 결과" in d.text
    assert c.get("/reports/2026-W01").status_code == 404


def test_year_end_week_spans_two_years(calendar_2026):
    """2026-12-28(월)~2027-01-03(일): 12/31·1/1 휴장이라 마지막 거래일은 12/30. 1/4(월) 개장 전 작업 뒤 'W53'으로 만든다."""
    db = calendar_2026
    add_instrument(db, "IDX:KOSPI", "코스피", market="INDEX")
    add_instrument(db, "IDX:KOSDAQ", "코스닥", market="INDEX")
    add_price(db, "IDX:KOSPI", date(2026, 12, 24), 250_000, scale=100)
    add_price(db, "IDX:KOSDAQ", date(2026, 12, 24), 80_000, scale=100)
    now = datetime(2027, 1, 4, 0, 30)  # UTC = 1/4(월) 09:30 KST
    assert readiness(db, now)[1] == "2026-12-30 KRX 공식 종가 미발표"  # 12/31(휴장)로 넘어가지 않음
    add_price(db, "IDX:KOSPI", date(2026, 12, 30), 255_000, scale=100)
    add_price(db, "IDX:KOSDAQ", date(2026, 12, 30), 80_000, scale=100)
    _pre_brief_done(db, day=date(2027, 1, 4))
    assert maybe_generate(db, now) == {"result": "created", "week_id": "2026-W53"}
    c = db.query(WeeklyReport).one().content
    assert c["period"]["first_trading_day"] == "2026-12-28" and c["period"]["last_trading_day"] == "2026-12-30"
    assert c["period"]["previous_close_day"] == "2026-12-24" and c["period"]["trading_days"] == 3
    assert {m["name"]: m["week_change_pct"] for m in c["market"]}["코스피"] == "2.00"
    assert "2026년 12월 28일~30일 주간" in render_markdown(c)
