"""Claude 직접 모의운용(paper.decision): 가설과 무관하게 Claude가 종목·비중을 정하고, 그날 KRX 공식 종가로 체결."""
from datetime import date, datetime

import pytest

from app.commands import CommandError, apply_command, parse_inbox_file
from app.jobs import fill_pending_close_orders
from app.models import PaperEvent
from app.paper.claude_trader import DecisionError, submit_decision
from app.paper.ledger import replay, verify_chain
from app.paper.lifecycle import register
from tests.conftest import add_instrument, add_price

DAY = date(2026, 11, 24)  # 화요일(합성 캘린더 거래일)
AT_1440 = datetime(2026, 11, 24, 5, 40)  # UTC = 14:40 KST
VIEW = "반도체 업황 회복 초기, 외국인 순매수 이어짐. 현금 일부 남김."


@pytest.fixture()
def world(calendar_2026):
    db = calendar_2026
    add_instrument(db, "005930", "합성전자", sector="반도체")  # 가설·조사 없음 — 그래도 살 수 있어야 함
    add_instrument(db, "000660", "합성하이닉스", sector="반도체")
    add_price(db, "005930", date(2026, 11, 23), 70_000)
    add_price(db, "000660", date(2026, 11, 23), 200_000)
    exp = register(db, "실험1", {"initial_capital": 1_000_000, "duration_trading_days": 5}, "owner:inbox")
    db.commit()
    return db, exp


def buy(code, w, reason="업황 회복 수혜"):
    return {"code": code, "side": "buy", "weight_bp": w, "reason": reason}


def test_claude_buys_without_hypothesis_and_fills_at_close(world):
    db, exp = world
    assert exp.execution_owner == "claude"
    msgs = submit_decision(db, {"market_view": VIEW, "orders": [buy("005930", 6000), buy("000660", 3000)]}, AT_1440)
    db.commit()
    assert "매수 2건" in msgs[0]
    assert exp.status == "운용중" and exp.start_date == DAY
    orders = [e.payload for e in db.query(PaperEvent).filter_by(experiment_id=exp.id, type="order")]
    assert {o["code"]: o["amount_krw"] for o in orders} == {"005930": 600_000, "000660": 300_000}
    assert all(o["invalidation_price"] is None and o["trade_date"] == DAY.isoformat() for o in orders)
    # 그날 종가 발표 전: 대기
    assert fill_pending_close_orders(db, datetime(2026, 11, 24, 7, 0))[str(exp.id)][0]["result"] == "waiting"
    add_price(db, "005930", DAY, 71_000)
    add_price(db, "000660", DAY, 205_000)
    db.commit()
    res = fill_pending_close_orders(db, datetime(2026, 11, 24, 8, 0))[str(exp.id)]
    assert [r["result"] for r in res] == ["filled", "filled"]
    st = replay(db, exp)
    q = {p.code: p.quantity for p in st.held}
    assert q == {"005930": 600_000 // 71_000, "000660": 300_000 // 205_000}
    assert st.cash > 0 and verify_chain(db, exp.id)[0]
    fills = db.query(PaperEvent).filter_by(experiment_id=exp.id, type="fill").all()
    assert len(fills) == 2 and all(f.payload["priceType"] == "official_close" for f in fills)


def test_full_buy_allowed_and_cash_never_negative(world):
    db, exp = world
    submit_decision(db, {"market_view": VIEW, "orders": [buy("005930", 10_000)]}, AT_1440)
    add_price(db, "005930", DAY, 70_000)
    db.commit()
    fill_pending_close_orders(db, datetime(2026, 11, 24, 8, 0))
    st = replay(db, exp)
    assert st.held[0].quantity == 14 and 0 <= st.cash < 70_000  # 100% 비중: 비용 포함 살 수 있는 만큼(차입 없음)


def test_sell_fraction_and_one_decision_per_day(world):
    db, exp = world
    submit_decision(db, {"market_view": VIEW, "orders": [buy("005930", 5000)]}, AT_1440)
    with pytest.raises(DecisionError, match="하루 한 번"):
        submit_decision(db, {"market_view": VIEW, "orders": []}, AT_1440)
    add_price(db, "005930", DAY, 70_000)
    db.commit()
    fill_pending_close_orders(db, datetime(2026, 11, 24, 8, 0))
    held = replay(db, exp).held[0].quantity
    nxt = datetime(2026, 11, 25, 5, 0)
    with pytest.raises(DecisionError, match="보유 없음"):
        submit_decision(db, {"market_view": VIEW, "orders": [{"code": "000660", "side": "sell", "fraction_bp": 10_000,
                                                             "reason": "x"}]}, nxt)
    submit_decision(db, {"market_view": VIEW, "orders": [{"code": "005930", "side": "sell", "fraction_bp": 5000,
                                                         "reason": "목표 일부 달성"}]}, nxt)
    order = db.query(PaperEvent).filter_by(experiment_id=exp.id, type="order").order_by(PaperEvent.seq.desc()).first()
    assert order.payload["quantity"] == held // 2


def test_rejects_after_cutoff_holiday_and_bad_payload(world):
    db, exp = world
    with pytest.raises(DecisionError, match="마감"):
        submit_decision(db, {"market_view": VIEW, "orders": []}, datetime(2026, 11, 24, 6, 25))  # 15:25 KST
    with pytest.raises(DecisionError, match="거래일"):
        submit_decision(db, {"market_view": VIEW, "orders": []}, datetime(2026, 11, 28, 5, 0))  # 토요일
    with pytest.raises(DecisionError, match="weight_bp"):
        submit_decision(db, {"market_view": VIEW, "orders": [buy("005930", 0)]}, AT_1440)
    with pytest.raises(DecisionError, match="마스터"):
        submit_decision(db, {"market_view": VIEW, "orders": [buy("999999", 100)]}, AT_1440)
    with pytest.raises(DecisionError, match="market_view"):
        submit_decision(db, {"market_view": "짧음", "orders": []}, AT_1440)
    assert exp.config_locked_at is None  # 거부된 제출은 시작일을 고정하지 않음


def test_paper_decision_only_from_claude_file():
    raw = b'{"author": "claude", "commands": [{"kind": "paper.decision", "payload": {}}]}'
    assert parse_inbox_file(raw)[0]["kind"] == "paper.decision"


def test_owner_cannot_submit_paper_decision(world):
    db, _ = world
    with pytest.raises(CommandError, match="Claude"):
        apply_command(db, "paper.decision", {"market_view": VIEW}, "owner:inbox")


def test_engine_owned_new_experiment_is_claimed_and_skipped_by_engine(world):
    """결정 직전에 등록된 실험(엔진 소유·실제 비용·판단 없음)은 Claude가 넘겨받고, 규칙 엔진은 건드리지 않는다."""
    from app.jobs import _job_paper_engine
    db, _ = world
    old = register(db, "실험1(이전 등록)", {"initial_capital": 1_000_000, "duration_trading_days": 5}, "owner:inbox")
    old.execution_owner = "engine"
    db.commit()
    out = _job_paper_engine(db, DAY, AT_1440)
    assert out[str(old.id)]["reason"] == "Claude 직접 운용 대상 실험"
    msgs = submit_decision(db, {"market_view": VIEW, "orders": [], "experiment_ids": [old.id]}, AT_1440)
    assert "주문 없음" in msgs[0] and old.execution_owner == "claude" and old.status == "운용중"
    note = db.query(PaperEvent).filter_by(experiment_id=old.id, type="lifecycle").all()
    assert any(e.payload.get("execution_owner") == "claude" for e in note)


def test_handler_registered():
    from app.commands import HANDLERS
    assert HANDLERS["paper.decision"].__name__ == "h_paper_decision"


def test_portfolio_snapshot_for_scheduled_task(world):
    from app.paper.claude_trader import portfolio_snapshot
    db, exp = world
    submit_decision(db, {"market_view": VIEW, "orders": [buy("005930", 5000)]}, AT_1440)
    snap = portfolio_snapshot(db)
    e = snap["experiments"][0]
    assert e["id"] == exp.id and e["cash"] == 1_000_000 and e["positions"] == []
    assert e["open_orders"][0]["amount_krw"] == 500_000 and e["last_decision"]["market_view"] == VIEW
    add_price(db, "005930", DAY, 70_000)
    db.commit()
    fill_pending_close_orders(db, datetime(2026, 11, 24, 8, 0))
    pos = portfolio_snapshot(db)["experiments"][0]["positions"][0]
    assert pos == {"code": "005930", "name": "합성전자", "quantity": 7, "avg_cost": 70_000}


def test_notify_handles_amount_based_buy_order(world):
    """Claude 매수 주문은 수량 없이 금액만 있다 — 알림이 KeyError로 통째 멈추면 안 된다(2026-12-18~21 실제 발생)."""
    from app.notify import collect
    db, exp = world
    collect(db)  # 시작 위치
    submit_decision(db, {"market_view": VIEW, "orders": [buy("005930", 6000), buy("000660", 3000, "x")]}, AT_1440)
    add_price(db, "005930", DAY, 71_000)
    add_price(db, "000660", DAY, 205_000)
    db.commit()
    fill_pending_close_orders(db, datetime(2026, 11, 24, 8, 0))
    lines = collect(db)
    assert any("주문: 매수 합성전자(005930) 600,000원어치" in x for x in lines), lines
    assert any("체결: 매수 합성전자(005930) 8주" in x and "71,000원" in x for x in lines), lines
    assert any("체결: 매수 합성하이닉스(000660) 1주" in x for x in lines), lines
    assert collect(db) == []  # 알림 위치가 앞으로 나아감(다시 보내지 않음)


def _etf_verdict(db, code, status):
    """ETF 검증 판 한 줄(합성). 상태만 의미 있음 — 판정 자체는 test_etf_research.py에서 검사."""
    from app.models import EtfResearchVersion
    from app.timeutil import utcnow
    db.add(EtfResearchVersion(code=code, checked_at=utcnow(), items={}, status=status, created_by="t"))
    db.flush()


def test_etf_buy_needs_latest_passing_etf_research(world):
    """ETF는 최신 ETF 검증 판이 '통과'일 때만 매수(레버리지·인버스·합성은 '차단' 판정이라 여기서 막힘). 매도는 막지 않음."""
    db, exp = world
    add_instrument(db, "069500", "합성200", sector=None, etf=True)
    add_price(db, "069500", date(2026, 11, 23), 40_000)
    db.commit()
    with pytest.raises(DecisionError, match="검증 판 없음"):
        submit_decision(db, {"market_view": VIEW, "orders": [buy("069500", 3000)]}, AT_1440)
    _etf_verdict(db, "069500", "통과")
    _etf_verdict(db, "069500", "차단")  # 최신 판 기준 — 예전 통과는 소용없음
    with pytest.raises(DecisionError, match="'차단'"):
        submit_decision(db, {"market_view": VIEW, "orders": [buy("069500", 3000), buy("005930", 3000)]}, AT_1440)
    assert db.query(PaperEvent).filter_by(experiment_id=exp.id, type="decision").count() == 0  # 파일 전체 거부
    _etf_verdict(db, "069500", "통과")
    msgs = submit_decision(db, {"market_view": VIEW, "orders": [buy("069500", 3000)]}, AT_1440)
    assert "매수 1건" in msgs[0]


def test_etf_sell_has_no_transaction_tax_and_verifies(world):
    """ETF 매도에는 증권거래세가 없다: 수수료만 차감하고 체결 기록에 ETF 표시를 남겨 정산 검증도 같은 값으로 한다."""
    from app.models import Instrument
    from app.money import real_trade_cost
    from app.paper.lifecycle import try_verify
    db, exp = world
    assert real_trade_cost(1_000_000, "sell", etf=True) == 140  # 수수료만
    add_instrument(db, "069500", "합성200", sector=None, etf=True)
    _etf_verdict(db, "069500", "통과")
    add_price(db, "069500", date(2026, 11, 23), 40_000)
    submit_decision(db, {"market_view": VIEW, "orders": [buy("069500", 5000), buy("005930", 4000)]}, AT_1440)
    add_price(db, "069500", DAY, 40_000)
    add_price(db, "005930", DAY, 70_000)
    db.commit()
    fill_pending_close_orders(db, datetime(2026, 11, 24, 8, 0))
    nxt = datetime(2026, 11, 25, 5, 0)
    submit_decision(db, {"market_view": VIEW, "orders": [
        {"code": "069500", "side": "sell", "fraction_bp": 10_000, "reason": "판단 변경"},
        {"code": "005930", "side": "sell", "fraction_bp": 10_000, "reason": "판단 변경"}]}, nxt)
    add_price(db, "069500", date(2026, 11, 25), 41_000)
    add_price(db, "005930", date(2026, 11, 25), 70_000)
    db.commit()
    fill_pending_close_orders(db, datetime(2026, 11, 25, 8, 0))
    sells = {f.payload["code"]: f.payload for f in db.query(PaperEvent).filter_by(experiment_id=exp.id, type="fill")
             if f.payload["side"] == "sell"}
    etf, stock = sells["069500"], sells["005930"]
    assert etf["etf"] is True and etf["cost"] == real_trade_cost(etf["quantity"] * 41_000, "sell", etf=True)
    assert "etf" not in stock and stock["cost"] == real_trade_cost(stock["quantity"] * 70_000, "sell")  # 주식은 그대로
    assert not [p for p in try_verify(db, exp, "test").get("problems", []) if "비용" in p or "ETF" in p]
    db.get(Instrument, "069500").is_etf = False  # 마스터와 기록이 어긋나면 검증에서 잡는다
    db.flush()
    assert any("ETF로 기록" in p for p in try_verify(db, exp, "test").get("problems", []))


def _etf_daily(db, code, d, close):
    from app.models import EtfDailyPrice
    db.add(EtfDailyPrice(code=code, trading_date=d, name="합성ETF", close=close, nav_x100=close * 100,
                         provider="krx", raw_sha256=f"{code}-{d}-{close}"))
    db.flush()


def test_etf_fills_and_values_at_krx_official_etf_close(world):
    """KRX 주식 일별 자료에는 ETF가 없으므로, ETF는 KRX 공식 ETF 일별 종가(etf_daily_prices)로 체결·평가한다.
    그날 ETF 자료를 받았는데 그 ETF만 없으면 만료(다른 날 가격으로 대체하지 않음)."""
    from app.services.market_data import paper_close
    db, exp = world
    add_instrument(db, "069500", "합성200", sector=None, etf=True)
    add_instrument(db, "102110", "합성TIGER", sector=None, etf=True)
    _etf_verdict(db, "069500", "통과")
    _etf_verdict(db, "102110", "통과")
    submit_decision(db, {"market_view": VIEW, "orders": [buy("069500", 5000)]}, AT_1440)
    add_price(db, "005930", DAY, 70_000)  # 주식 자료만 들어온 상태: ETF는 기다린다(주식 자료로 '그날 다 받음' 판단 안 함)
    db.commit()
    from app.jobs import fill_pending_close_orders as fill
    assert fill(db, datetime(2026, 11, 24, 8, 0))[str(exp.id)][0]["result"] == "waiting"
    _etf_daily(db, "069500", DAY, 40_000)
    db.commit()
    res = fill(db, datetime(2026, 11, 24, 9, 0))[str(exp.id)]
    assert res == [{"order_id": res[0]["order_id"], "result": "filled", "price": 40_000}]
    f = db.query(PaperEvent).filter_by(experiment_id=exp.id, type="fill").one().payload
    assert f["etf"] is True and "etf_daily_price_id" in f and "official_price_id" not in f
    assert f["quantity"] == 500_000 // 40_000 and verify_chain(db, exp.id)[0]
    # 다음 날: 보유 ETF의 직전 종가도 ETF 표에서 찾아 NAV 계산(없으면 'NAV 계산 불가'로 거부됐을 것)
    nxt = datetime(2026, 11, 25, 5, 0)
    submit_decision(db, {"market_view": VIEW, "orders": [buy("102110", 2000)]}, nxt)
    _etf_daily(db, "069500", date(2026, 11, 25), 41_000)  # 그날 ETF 자료는 받았는데 102110만 없음 → 만료
    db.commit()
    res = fill(db, datetime(2026, 11, 25, 8, 0))[str(exp.id)]
    assert [r["result"] for r in res] == ["expired"]
    assert paper_close(db, "069500", date(2026, 11, 25)).close == 41_000
    assert paper_close(db, "005930", date(2026, 11, 25)) is None  # 주식은 ETF 표를 보지 않음
