"""모의운용: 합성 데이터와 가짜 AI·가짜 시세로 전체 흐름을 검증한다(운영 원장에 넣지 않음)."""
from datetime import date, datetime, timedelta

import pytest

from app.models import Experiment, InvestorFlow, LedgerViolation, PaperEvent
from app.paper import risk
from app.paper.engine import Engine
from app.paper.execution import execute_immediate
from app.paper.ledger import PaperViolation, append_event, replay, verify_chain
from app.paper.lifecycle import LifecycleError, discard, end_and_settle, register, verified_summary
from app.providers.base import ProviderResult, PStatus
from app.services.hypotheses import issue
from app.services.research import submit_research
from app.services.settings_store import get_setting, put_setting
from app.timeutil import KST
from tests.conftest import add_instrument, add_price, add_source, naver_payload, research_items

TODAY = date(2026, 11, 24)
CFG = {"initial_capital": 1_000_000, "duration_trading_days": 3, "max_positions": 3, "max_position_bp": 3500,
       "cost_bps": 15}


class FakeClock:
    def __init__(self, start: datetime):
        self.t = start

    def now(self):
        return self.t

    def sleep(self, s):
        self.t += timedelta(seconds=s)


class FakeAI:
    configured = True
    model = "fake-model"

    def __init__(self, data):
        self.data = data

    def generate_json(self, task, materials, schema):
        assert "holdings" not in str(materials)  # 개인 보유종목은 전달하지 않음
        return ProviderResult(PStatus.OK, data=self.data)


class FakeQuote:
    """offsets: 결정 이후 호출마다 원자료 시각(초). 음수면 결정 이전 가격."""
    enabled = True

    def __init__(self, clock, offsets, price="70,000", lag=0.5):
        self.clock, self.offsets, self.price, self.lag, self.calls = clock, list(offsets), price, lag, 0

    def fetch(self, code):
        off = self.offsets[min(self.calls, len(self.offsets) - 1)]
        self.calls += 1
        src = (self.clock.now() + timedelta(seconds=off)).replace(tzinfo=None)
        from datetime import timezone
        t = src.replace(tzinfo=timezone.utc).astimezone(KST).isoformat()
        import json
        payload = naver_payload(code=code, price=self.price, t=t)
        self.clock.t += timedelta(seconds=self.lag)
        return ProviderResult(PStatus.OK, data=payload, raw_text=json.dumps(payload), url="https://polling.test/")


def ai_buy(code="005930", inval=68000, weight=3000):
    return {"compared": [{"code": code, "scores": {k: 2 for k in ("catalyst", "improvement", "flow", "relative_strength",
                                                                  "macro_fit")},
                          "action": "buy", "catalyst": "수주 공시", "not_priced_reason": "공시 직후",
                          "counter_scenario": "계약 취소", "invalidation_condition": "계약 해지 공시 또는 68,000원 이탈",
                          "invalidation_price": inval, "next_check": "다음 주 실적", "event_risk": "실적 발표 전",
                          "reward_scenario_pct": 6.0, "target_weight_bp": weight}],
            "position_reviews": []}


@pytest.fixture()
def world(calendar_2026):
    db = calendar_2026
    add_instrument(db, "005930", "합성전자", sector="반도체")
    rv = submit_research(db, "005930", {"items": research_items(db), "liquidity_ok": True}, "t")
    add_price(db, "005930", date(2026, 11, 23), 70000, value=50_000_000_000)
    src = add_source(db, "A")
    issue(db, {"code": "005930", "research_version_id": rv.id, "catalyst": "수주", "not_priced_reason": "직후",
               "counter_scenario": "취소", "invalidation": "해지", "next_check": "실적", "direction": "up",
               "confidence": "보통", "scores": {"catalyst": 2, "improvement": 2, "flow": 2, "relative_strength": 1,
                                                "macro_fit": 1}, "source_ids": [src.id], "flow_source_ids": [src.id]},
          "t", today=TODAY)
    db.add(InvestorFlow(code="005930", trading_date=TODAY, checked_at=datetime(2026, 11, 24, 0, 50), scope="KRX_REGULAR",
                        investor_type="foreign", net_value_krw=1_000_000_000, unit="KRW", provider="synthetic",
                        grade="B", raw_sha256="0" * 64))
    put_setting(db, "naver_validation", {"confirmed_by_owner": True})
    db.commit()
    return db


def clock_at_10am():
    return FakeClock(datetime(2026, 11, 24, 1, 0, 0))  # UTC = 10:00 KST


def test_register_validates_and_locks_on_first_decision(world):
    db = world
    with pytest.raises(LifecycleError):
        register(db, "bad", {**CFG, "cost_bps": -1}, "owner:t")
    exp = register(db, "실험", CFG, "owner:t")
    db.commit()
    assert exp.status == "첫판단대기" and exp.start_date is None
    clock = clock_at_10am()
    out = Engine(db, ai=FakeAI(ai_buy()), quote=FakeQuote(clock, [5]), clock=clock, poll_interval=5).run_cycle(exp)
    db.commit()
    assert out["result"] == "decided"
    assert exp.status == "운용중" and exp.start_date == TODAY and exp.end_date == date(2026, 11, 26)
    exp.cost_bps = 1
    with pytest.raises(LedgerViolation):
        db.flush()


def test_without_intraday_quote_engine_runs_daily_close_mode(world):
    """장중 시세 공급자가 없으면(계좌 없음) 운영 오류가 아니라 daily 모드: 하루 한 번 판단, 그날 공식 종가로 체결."""
    db = world
    exp = register(db, "실험", CFG, "owner:t")
    db.commit()
    clock = clock_at_10am()

    class OffQuote(FakeQuote):  # 장중 시세 공급자 미연결(KIS 키 없음·네이버 꺼짐)
        enabled = False
    quote = OffQuote(clock, [5])
    eng = Engine(db, ai=NoAI(), quote=quote, clock=clock)
    assert eng.mode == "daily"
    out = eng.run_cycle(exp)
    db.commit()
    assert out["result"] == "decided", out
    assert [o["result"] for o in out["orders"]] == ["pending_close"] and quote.calls == 0  # 장중 시세 조회 없음
    decision = db.query(PaperEvent).filter_by(experiment_id=exp.id, type="decision").one()
    assert decision.payload["mode"] == "daily" and decision.payload["executionPolicy"] == "official-close-v1"
    assert not replay(db, exp).held
    # 같은 날 다시 돌면 새 판단 없음
    clock.t += timedelta(minutes=30)
    assert Engine(db, ai=NoAI(), quote=quote, clock=clock).run_cycle(exp)["result"] == "skipped"
    # 다음 날 아침: 그날(11/24) 공식 종가가 들어오면 그 값으로만 체결
    from app.jobs import fill_pending_close_orders
    morning = datetime(2026, 11, 24, 23, 40)  # UTC = 11/25 08:40 KST
    assert fill_pending_close_orders(db, morning)[str(exp.id)][0]["result"] == "waiting"
    add_price(db, "005930", TODAY, 71_000)
    db.commit()
    res = fill_pending_close_orders(db, morning)[str(exp.id)]
    assert res[0]["result"] == "filled" and res[0]["price"] == 71_000
    fill = db.query(PaperEvent).filter_by(experiment_id=exp.id, type="fill").one()
    assert fill.payload["priceType"] == "official_close" and fill.payload["observedAt"].startswith("2026-11-24T15:30")
    assert replay(db, exp).held[0].quantity > 0 and verify_chain(db, exp.id)[0]


def test_daily_close_order_expires_when_day_has_no_close(world):
    from app.paper.execution import fill_close_orders
    from app.services.market_data import mark_full_day
    db = world
    exp = register(db, "실험", CFG, "owner:t")
    db.commit()
    clock = clock_at_10am()

    class OffQuote(FakeQuote):
        enabled = False
    Engine(db, ai=NoAI(), quote=OffQuote(clock, [5]), clock=clock).run_cycle(exp)
    mark_full_day(db, TODAY)  # 그날 전체 종목 자료는 받았는데 이 종목 종가만 없음(거래정지 등)
    out = fill_close_orders(db, exp, datetime(2026, 11, 24, 23, 40), get_setting(db, "paper_defaults"), actor="engine")
    assert out[0]["result"] == "expired" and not replay(db, exp).open_orders


def test_gather_candidates_flow_optional_and_alert_blocks(world):
    from app.paper.engine import gather_candidates
    from app.services.alerts import add_alert
    db = world
    cfg = {**get_setting(db, "paper_defaults"), "min_trading_value_krw": 1_000_000_000}
    day = date(2026, 11, 25)  # 이 날 수급 기록 없음
    assert any("수급" in u for u in gather_candidates(db, day, cfg)[0].unmet)
    assert not gather_candidates(db, day, cfg, require_flow=False)[0].unmet
    add_alert(db, code="005930", kind="dart", severity="주의", title="소송등의제기", url="https://dart.test/1",
              check="official", added_by="t", dedupe_key="t1", published_date=day)
    assert any("주의 경고" in u for u in gather_candidates(db, day, cfg, require_flow=False)[0].unmet)


def test_full_immediate_fill_and_live_verification(world):
    from app.jobs import run_job
    from app.services.system_status import live_execution_verified
    db = world
    exp = register(db, "실험", CFG, "owner:t")
    db.commit()
    clock = clock_at_10am()
    out = Engine(db, ai=FakeAI(ai_buy()), quote=FakeQuote(clock, [3]), clock=clock).run_cycle(exp)
    db.commit()
    assert out["orders"][0]["result"] == "filled"
    fill = db.query(PaperEvent).filter_by(type="fill").one()
    order = db.query(PaperEvent).filter_by(type="order").one()
    p = fill.payload
    assert p["filledAt"] == p["observedAt"] and p["sourceGrade"] == "B" and p["priceType"] == "immediate"
    assert p["executionEvidenceVersion"] == "source-krx-observation-v1" and p["fill_price"] == 70000
    assert order.payload["createdAt"] == order.payload["executionAt"] == order.payload["decisionAt"]
    assert datetime.fromisoformat(p["observedAt"]) > datetime.fromisoformat(order.payload["decisionAt"])
    st = replay(db, exp)
    assert st.positions["005930"].quantity == 4 and st.cash == 1_000_000 - 280_000 - 420
    assert verify_chain(db, exp.id)[0]
    assert live_execution_verified(db)[0] is False  # 감사 전에는 false
    now = datetime(2026, 11, 24, 11, 0, tzinfo=KST)
    run = run_job("intraday_audit", "2026-11-24T11:00", now.date(), now)
    assert run.status == "succeeded"
    db.expire_all()
    assert live_execution_verified(db)[0] is True
    # 중복 체결 차단
    res = execute_immediate(db, exp, order.payload, FakeQuote(clock, [3]).fetch, {}, get_setting(db, "paper_defaults"),
                            actor="engine", clock=clock)
    assert res["result"] == "blocked"


def test_pre_decision_price_rejected_then_first_eligible_used(world):
    db = world
    exp = register(db, "실험", CFG, "owner:t")
    clock = clock_at_10am()
    quote = FakeQuote(clock, [-30, 10], price="70,000")
    Engine(db, ai=FakeAI(ai_buy()), quote=quote, clock=clock, poll_interval=5).run_cycle(exp)
    fill = db.query(PaperEvent).filter_by(type="fill").one()
    assert quote.calls == 2
    from app.models import Observation
    first = db.query(Observation).order_by(Observation.id).first()
    assert first.eligible  # 원본 필드는 적격이지만
    assert fill.payload["observation_id"] != first.id  # 결정 이전 시각이라 쓰지 않음


def test_window_expiry_no_carry_over(world):
    db = world
    exp = register(db, "실험", CFG, "owner:t")
    clock = clock_at_10am()
    # 매 조회의 원자료 시각이 결정 시각 이전(또는 같음)에 머무는 상황 → 창 안에 적격 관측 없음
    quote = FakeQuote(clock, [-5, -60, -100, -200], lag=20)
    out = Engine(db, ai=FakeAI(ai_buy()), quote=quote, clock=clock, poll_interval=30).run_cycle(exp)
    assert quote.calls == 3
    assert out["orders"][0]["result"] == "expired"
    exp_ev = db.query(PaperEvent).filter_by(type="expiry").one()
    assert "120초" in exp_ev.payload["reason"]
    assert replay(db, exp).open_orders == {}  # 이월 없음


def test_revalidation_at_fill_price_cancels(world):
    db = world
    # 손실 한도는 2026-12-16부터 기본값이 '없음'이지만, 설정으로 켜면 체결가 기준으로 다시 검사한다.
    put_setting(db, "paper_defaults", {**get_setting(db, "paper_defaults"), "max_loss_bp_of_nav": 100})
    db.commit()
    exp = register(db, "실험", CFG, "owner:t")
    clock = clock_at_10am()
    out = Engine(db, ai=FakeAI(ai_buy()), quote=FakeQuote(clock, [3], price="70,500"), clock=clock).run_cycle(exp)
    assert out["orders"][0]["result"] == "cancelled"
    assert "NAV" in db.query(PaperEvent).filter_by(type="cancel").one().payload["reason"]


def test_single_execution_owner_and_terminal_block(world):
    db = world
    exp = register(db, "실험", CFG, "owner:t")
    with pytest.raises(PaperViolation):
        append_event(db, exp, "decision", {"x": 1}, datetime(2026, 11, 24, 1, 0), actor="audit")
    discard(db, exp, "테스트 폐기", "owner:t")
    with pytest.raises(PaperViolation):
        append_event(db, exp, "order", {"order_id": "o"}, datetime(2026, 11, 24, 1, 0), actor="engine")
    exp.status = "운용중"
    with pytest.raises(LedgerViolation):
        db.flush()


def test_paper_events_append_only(world):
    db = world
    exp = register(db, "실험", CFG, "owner:t")
    ev = db.query(PaperEvent).filter_by(experiment_id=exp.id).first()
    ev.payload = {"changed": True}
    with pytest.raises(LedgerViolation):
        db.flush()


def test_chain_detects_tampering(world):
    db = world
    exp = register(db, "실험", CFG, "owner:t")
    db.commit()
    db.execute(PaperEvent.__table__.update().values(payload={"tampered": True}))  # ORM 우회 변조 시뮬레이션
    db.commit()
    ok, msg = verify_chain(db, exp.id)
    assert not ok and "변조" in msg


def test_risk_rules():
    exp = Experiment(initial_capital=1_000_000, duration_trading_days=5, max_positions=1, max_position_bp=3500, cost_bps=15)
    from app.paper.ledger import Position, State
    cfg = {"max_loss_bp_of_nav": 100, "exploration_min_bp": 1000, "exploration_max_bp": 1500, "max_sector_bp": 5000}
    st = State(cash=1_000_000)
    ok = risk.BuyPlan("A", 4, 70000, 68000, "반도체", False)
    assert risk.check_buy(exp, st, ok, {}, cfg) == []
    assert any("최대 비중" in v for v in risk.check_buy(exp, st, risk.BuyPlan("A", 6, 70000, 69000, None, False), {}, cfg))
    assert any("NAV 1.0%" in v for v in risk.check_buy(exp, st, risk.BuyPlan("A", 4, 70000, 60000, None, False), {}, cfg))
    assert risk.check_buy(exp, st, risk.BuyPlan("A", 0, 70000, 68000, None, False), {}, cfg)
    poor = State(cash=100_000)
    assert any("현금 부족" in v for v in risk.check_buy(exp, poor, ok, {}, cfg))
    held = State(cash=500_000, positions={"B": Position("B", 1, 100_000)})
    assert any("최대 보유" in v for v in risk.check_buy(exp, held, ok, {"B": 100_000}, cfg))
    assert risk.check_sell(st, "A", 1)  # 공매도 금지
    qty = risk.size_buy(exp, st, 70000, 68000, 3000, {}, cfg)
    assert qty == 4 and risk.check_buy(exp, st, risk.BuyPlan("A", qty, 70000, 68000, None, False), {}, cfg) == []


def test_settlement_verified_pending_and_average(world):
    db = world
    exp = register(db, "실험", CFG, "owner:t")
    clock = clock_at_10am()
    Engine(db, ai=FakeAI(ai_buy()), quote=FakeQuote(clock, [3]), clock=clock).run_cycle(exp)
    other = register(db, "다른 실험", {**CFG, "initial_capital": 2_000_000}, "owner:t")
    assert replay(db, other).cash == 2_000_000  # 실험별 자본 분리
    db.commit()
    assert verified_summary(db)["label"] == "산출 대기"
    assert end_and_settle(db, exp, date(2026, 11, 25))["result"] == "not_due"
    out = end_and_settle(db, exp, date(2026, 11, 26))
    assert out["result"] == "pending" and "기간 연장 없이" in out["problems"][0]
    assert exp.status == "정산대기" and exp.end_date == date(2026, 11, 26)
    with pytest.raises(PaperViolation):  # 종료 후 판단·주문 금지
        append_event(db, exp, "order", {"order_id": "late"}, clock.now(), actor="engine")
    add_price(db, "005930", date(2026, 11, 26), 72000)
    out = end_and_settle(db, exp, date(2026, 11, 26))
    assert out["result"] == "verified"
    expected_nav = 1_000_000 - 280_420 + 4 * 72000
    assert out["nav"] == expected_nav
    summary = verified_summary(db)
    assert summary["average_return_pct"] is not None and len(summary["excluded"]) == 1


# ---------------------------------------------------------------- KIS 현재가 + 규칙 기반 판단(AI 판단기 없음)

class NoAI:
    configured = False
    model = "none"


class FakeKisQuote:
    """KIS 현재가 흉내. 응답 시각 = 수신 시각."""
    enabled = True
    name = "kis"

    def __init__(self, clock, price=70_000, lag=0.5):
        self.clock, self.price, self.lag, self.calls = clock, price, lag, 0

    def fetch(self, code):
        self.calls += 1
        self.clock.t += timedelta(seconds=self.lag)
        return ProviderResult(PStatus.OK, data={"price": self.price, "temp_stop": "N", "raw_sha256": "k" * 64},
                              raw_text="{}", url="https://openapi.test/", meta={"provider": "kis"})


def test_rule_decider_buys_with_kis_quote_and_stops_out(world):
    db = world
    exp = register(db, "장중 규칙", CFG, "owner:t")
    db.commit()
    clock = clock_at_10am()
    quote = FakeKisQuote(clock)
    out = Engine(db, ai=NoAI(), quote=quote, clock=clock, poll_interval=5).run_cycle(exp)
    db.commit()
    assert out["result"] == "decided", out
    assert [o["result"] for o in out["orders"]] == ["filled"], out
    st = replay(db, exp)
    assert len(st.held) == 1 and st.held[0].invalidation_price == 70_000 * 9200 // 10_000
    decision = db.query(PaperEvent).filter_by(experiment_id=exp.id, type="decision").first()
    assert decision.payload["ai_model"] == "rules-hypothesis-v2"
    assert verify_chain(db, exp.id)[0]
    # 다음 주기: 현재가가 손절선 아래로 떨어져도 기본값(가격 손절 없음)이면 팔지 않는다(2026-12-16 소유자 결정)
    clock.t += timedelta(minutes=15)
    quote.price = 64_000
    out_hold = Engine(db, ai=NoAI(), quote=quote, clock=clock, poll_interval=5).run_cycle(exp)
    db.commit()
    assert not any(o["side"] == "sell" for o in out_hold.get("orders", [])), out_hold
    assert replay(db, exp).held
    # 설정으로 가격 손절을 켜면 예전처럼 매도
    put_setting(db, "paper_defaults", {**get_setting(db, "paper_defaults"), "price_stop_enabled": True})
    db.commit()
    clock.t += timedelta(minutes=15)
    out2 = Engine(db, ai=NoAI(), quote=quote, clock=clock, poll_interval=5).run_cycle(exp)
    db.commit()
    assert any(o["side"] == "sell" and o["result"] == "filled" for o in out2["orders"]), out2
    assert not replay(db, exp).held


def test_kis_observation_outside_session_is_ineligible(world):
    from app.services.market_data import record_observation
    db = world
    res = ProviderResult(PStatus.OK, data={"price": 70_000, "temp_stop": "N"}, raw_text="{}", url="https://x.test/",
                         meta={"provider": "kis"})
    night = datetime(2026, 11, 24, 12, 0)  # UTC 12:00 = KST 21:00
    obs = record_observation(db, "005930", res, night, night)
    assert obs.provider == "kis" and not obs.eligible and "정규장" in obs.ineligible_reason
    ok = record_observation(db, "005930", res, datetime(2026, 11, 24, 1, 0), datetime(2026, 11, 24, 1, 0, 1))
    assert ok.eligible and ok.source_time == datetime(2026, 11, 24, 1, 0, 1)


def test_dart_danger_alert_sells_held_position_same_day(world):
    """daily 모드: 오전 판단으로 산 뒤 장중 DART 위험 공시가 잡히면 그날 종가 매도 주문을 낸다."""
    from app.models import Instrument
    from app.services.alerts import classify_report, dart_watch
    assert classify_report("주요사항보고서(유상증자결정)") == ("위험", "유상증자결정")
    assert classify_report("매매거래정지및정지해제(중요내용공시)")[0] == "주의"
    assert classify_report("분기보고서 (2026.09)") is None
    db = world
    exp = register(db, "실험", CFG, "owner:t")
    db.commit()
    clock = clock_at_10am()

    class OffQuote(FakeQuote):
        enabled = False
    Engine(db, ai=NoAI(), quote=OffQuote(clock, [5]), clock=clock).run_cycle(exp)
    add_price(db, "005930", TODAY, 70_000)
    from app.paper.execution import fill_close_orders
    fill_close_orders(db, exp, datetime(2026, 11, 24, 23, 40), get_setting(db, "paper_defaults"), actor="engine")
    assert replay(db, exp).held
    db.get(Instrument, "005930").corp_code = "00126380"

    class FakeDart:
        api_key = "k"

        def disclosures(self, corp, start, end):
            return ProviderResult(PStatus.OK, data=[{"rcept_no": "20261125000123", "report_nm": "주요사항보고서(유상증자결정)",
                                                     "rcept_dt": "20261125", "url": "https://dart.fss.or.kr/x"},
                                                    {"rcept_no": "20261125000124", "report_nm": "분기보고서",
                                                     "rcept_dt": "20261125", "url": "https://dart.fss.or.kr/y"}])
    day2 = date(2026, 11, 25)
    out = dart_watch(db, ["005930"], day2, provider=FakeDart())
    assert [a["severity"] for a in out["new_alerts"]] == ["위험"]
    assert dart_watch(db, ["005930"], day2, provider=FakeDart())["new_alerts"] == []  # 같은 공시는 한 번만
    db.commit()
    clock.t = datetime(2026, 11, 25, 4, 0)  # 13:00 KST
    out2 = Engine(db, ai=NoAI(), quote=OffQuote(clock, [5]), clock=clock).run_cycle(exp)
    sells = [o for o in out2["orders"] if o["side"] == "sell"]
    assert sells and sells[0]["result"] == "pending_close", out2
    assert not any(o["side"] == "buy" for o in out2["orders"])  # 위험 경고 종목은 신규 매수 차단


def test_notify_lists_paper_order_and_fill(world):
    from app.notify import collect
    db = world
    collect(db)  # 시작 위치
    exp = register(db, "실험", CFG, "owner:t")
    db.commit()
    clock = clock_at_10am()

    class OffQuote(FakeQuote):
        enabled = False
    Engine(db, ai=NoAI(), quote=OffQuote(clock, [5]), clock=clock).run_cycle(exp)
    add_price(db, "005930", TODAY, 71_000)
    from app.jobs import fill_pending_close_orders
    fill_pending_close_orders(db, datetime(2026, 11, 24, 23, 40))
    lines = collect(db)
    assert any("주문: 매수" in x and "종가 체결 예정" in x for x in lines), lines
    assert any("체결: 매수" in x and "71,000원" in x for x in lines), lines
    assert any("실험 상태: 운용중" in x for x in lines)


def test_take_profit_rule_off_by_default_and_sells_when_enabled(world):
    from app.paper.execution import fill_close_orders
    from app.services.settings_store import put_setting
    db = world
    exp = register(db, "실험", {**CFG, "duration_trading_days": 10}, "owner:t")
    db.commit()
    clock = clock_at_10am()

    class OffQuote(FakeQuote):
        enabled = False
    Engine(db, ai=NoAI(), quote=OffQuote(clock, [5]), clock=clock).run_cycle(exp)
    add_price(db, "005930", TODAY, 70_000)
    fill_close_orders(db, exp, datetime(2026, 11, 24, 23, 40), get_setting(db, "paper_defaults"), actor="engine")
    add_price(db, "005930", date(2026, 11, 25), 74_000)  # +5.7%
    clock.t = datetime(2026, 11, 26, 1, 0)  # 11/26 10:00 KST
    out = Engine(db, ai=NoAI(), quote=OffQuote(clock, [5]), clock=clock).run_cycle(exp)
    assert not any(o["side"] == "sell" for o in out.get("orders", []))  # 기본: 익절 꺼짐
    put_setting(db, "paper_defaults", {**get_setting(db, "paper_defaults"), "take_profit_bp": 500})
    db.commit()
    clock.t = datetime(2026, 11, 27, 1, 0)
    fill_close_orders(db, exp, clock.t, get_setting(db, "paper_defaults"), actor="engine")
    add_price(db, "005930", date(2026, 11, 26), 80_000)
    out2 = Engine(db, ai=NoAI(), quote=OffQuote(clock, [5]), clock=clock).run_cycle(exp)
    assert any(o["side"] == "sell" for o in out2.get("orders", [])), out2
    dec = [e for e in db.query(PaperEvent).filter_by(experiment_id=exp.id, type="decision")][-1]
    assert any(r.get("thesis_status") == "목표 도달" for r in dec.payload.get("position_reviews", []))


def test_real_cost_model_commission_and_sell_tax():
    """2026-12-16 소유자 결정: 수수료 0.0140527%(매수·매도) + 매도 증권거래세 0.20%, 원 미만 절사."""
    from app.money import real_trade_cost
    assert real_trade_cost(1_000_000, "buy") == 140          # 1,000,000 × 0.0140527% = 140.527 → 140
    assert real_trade_cost(1_000_000, "sell") == 140 + 2_000  # + 0.20% 거래세
    assert real_trade_cost(0, "sell") == 0


def test_register_without_limits_uses_auto_and_real_cost(world):
    db = world
    exp = register(db, "자동", {"initial_capital": 1_000_000, "duration_trading_days": 5}, "owner:t")
    assert exp.cost_model == "krx-real-2026" and exp.cost_bps == 0
    assert exp.max_positions == 20 and exp.max_position_bp == 10_000  # 제한 없음
    assert exp.execution_owner == "claude"  # 모의투자는 가설과 별개로 Claude가 직접 운용
    legacy = register(db, "예전", CFG, "owner:t")
    assert legacy.cost_model == "flat-bps-v1" and legacy.cost_bps == 15 and legacy.execution_owner == "engine"


def test_single_candidate_can_take_most_of_cash_in_daily_mode(world):
    """후보 1개·보유 없음이면 한 종목에 몰아서 산다(손절선만, 손실·업종 한도 없음). 종가가 조금 올라도 체결된다."""
    db = world
    exp = register(db, "풀매수", {"initial_capital": 1_000_000, "duration_trading_days": 3}, "owner:t")
    exp.execution_owner = "engine"  # 엔진 규칙 자체 검증(새 실험은 기본이 Claude 직접 운용)
    db.commit()
    clock = clock_at_10am()

    class OffQuote(FakeQuote):
        enabled = False
    out = Engine(db, ai=NoAI(), quote=OffQuote(clock, [5]), clock=clock).run_cycle(exp)
    db.commit()
    assert out["result"] == "decided", out
    order = db.query(PaperEvent).filter_by(experiment_id=exp.id, type="order").one().payload
    from app.jobs import fill_pending_close_orders
    add_price(db, "005930", TODAY, 72_000)  # 직전 종가보다 약 3% 상승
    db.commit()
    res = fill_pending_close_orders(db, datetime(2026, 11, 24, 23, 40))[str(exp.id)]
    assert res[0]["result"] == "filled", res
    fill = db.query(PaperEvent).filter_by(experiment_id=exp.id, type="fill").one().payload
    invested = order["quantity"] * 72_000
    assert 600_000 < invested <= 700_000, invested  # 자산의 70%(나머지는 추가매수용). 예전 규칙이면 약 12%만 샀음
    assert fill["cost"] == invested * 140_527 // 1_000_000_000  # 매수: 수수료만
    st = replay(db, exp)
    assert st.cash == 1_000_000 - invested - fill["cost"] and st.cash >= 0


def test_add_on_buy_when_price_falls_ten_percent(world):
    """가격 손절 없음: 평균 매수가보다 10% 이상 떨어지고 가설이 살아 있으면 남은 현금의 절반으로 추가매수."""
    from app.jobs import fill_pending_close_orders
    db = world
    exp = register(db, "물타기", {"initial_capital": 1_000_000, "duration_trading_days": 5}, "owner:t")
    exp.execution_owner = "engine"  # 엔진 규칙 자체 검증(새 실험은 기본이 Claude 직접 운용)
    db.commit()

    class OffQuote(FakeQuote):
        enabled = False
    clock = clock_at_10am()
    Engine(db, ai=NoAI(), quote=OffQuote(clock, [5]), clock=clock).run_cycle(exp)
    add_price(db, "005930", TODAY, 72_000)
    db.commit()
    fill_pending_close_orders(db, datetime(2026, 11, 24, 23, 40))
    st = replay(db, exp)
    first_qty, cash_after_first = st.held[0].quantity, st.cash
    # 11/25 종가가 평균 매수가(72,000)보다 12.5% 낮음 → 11/26 판단에서 추가매수, 매도 없음
    add_price(db, "005930", date(2026, 11, 25), 63_000)
    db.commit()
    clock2 = FakeClock(datetime(2026, 11, 26, 1, 0, 0))
    out = Engine(db, ai=NoAI(), quote=OffQuote(clock2, [5]), clock=clock2).run_cycle(exp)
    db.commit()
    assert out["result"] == "decided", out
    assert [o["side"] for o in out["orders"]] == ["buy"], out
    order = db.query(PaperEvent).filter_by(experiment_id=exp.id, type="order").order_by(PaperEvent.seq.desc()).first()
    spend = order.payload["quantity"] * 63_000
    assert cash_after_first * 0.35 < spend <= cash_after_first * 0.5, (spend, cash_after_first)
    assert first_qty > 0


def test_settle_overdue_settles_pending_next_morning_only_for_past_end_dates(world):
    """종료일 공식 종가가 다음 거래일 아침에 들어오면, 마감 후 정산(16:30)까지 기다리지 않고 개장 전에 정산한다."""
    from app.jobs import settle_overdue
    db = world
    exp = register(db, "실험", CFG, "owner:t")
    clock = clock_at_10am()
    Engine(db, ai=FakeAI(ai_buy()), quote=FakeQuote(clock, [3]), clock=clock).run_cycle(exp)
    db.commit()
    assert end_and_settle(db, exp, date(2026, 11, 26))["result"] == "pending"  # 종료일 종가 미발표
    db.commit()
    assert settle_overdue(db, date(2026, 11, 26)) == {}  # 종료일 당일은 마감 후 정산 몫
    out = settle_overdue(db, date(2026, 11, 27))
    assert out[str(exp.id)]["result"] == "pending"  # 아직 자료 없음 → 계속 대기(기간 연장 없음)
    add_price(db, "005930", date(2026, 11, 26), 72000)
    db.commit()
    out = settle_overdue(db, date(2026, 11, 27))
    assert out[str(exp.id)]["result"] == "verified" and exp.status == "검증완료"
    assert settle_overdue(db, date(2026, 11, 27)) == {}  # 한 번만 정산
