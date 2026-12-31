"""ETF 가설 발행·판정(ETF 검증 판 + KRX 공식 ETF 종가). 합성 자료 — 실제 KRX·운용사 값이 아님."""
from datetime import date

import pytest

from app.commands import CommandError, apply_command
from app.models import Hypothesis, LedgerViolation
from app.services import etf_metrics as em
from app.services import evaluation
from app.services.etf_research import submit_etf_research
from app.services.hypotheses import IssueRejected, issue
from app.services.portability import export_compat
from tests.conftest import add_source
from tests.test_etf_metrics import AS_OF, _add, _fill
from tests.test_etf_research import PROFILE, _etf, _items
from tests.test_research_hypotheses import _passed_research

TODAY = date(2026, 12, 23)  # 기준일 = 마지막 공식 ETF 자료일 12/22


def _payload(db, rv_id=None, **kw):
    src = add_source(db, "A")
    p = {"code": "069500", "catalyst": "자금 유입 공시", "not_priced_reason": "아직 반영 전",
         "counter_scenario": "유입 중단", "invalidation": "운용사 상장폐지 공시", "next_check": "다음 주",
         "direction": "up", "confidence": "보통",
         "scores": {"catalyst": 2, "improvement": 2, "flow": 1, "relative_strength": 1, "macro_fit": 1},
         "source_ids": [src.id], "flow_source_ids": [src.id], **kw}
    if rv_id is not None:
        p["etf_research_version_id"] = rv_id
    return p


def _passed_etf(db):
    _etf(db)
    days = _fill(db, em.TRACKING_DAYS + 1)
    rv = submit_etf_research(db, "069500", {"items": _items(db), "profile": PROFILE}, "t")
    assert rv.status == "통과", rv.failed_reasons
    return rv, days


def test_etf_hypothesis_uses_etf_research_and_official_etf_close(calendar_2026):
    db = calendar_2026
    rv, days = _passed_etf(db)
    h = issue(db, _payload(db, rv.id), "ai:claude", today=TODAY)
    db.commit()
    base = db.get(em.EtfDailyPrice, h.base_etf_price_id)
    assert base.trading_date == AS_OF and h.base_price == base.close and h.base_date == AS_OF
    assert h.base_price_id is None and h.research_version_id is None and h.etf_research_version_id == rv.id
    assert h.short_date == date(2026, 12, 28)  # 12/23·12/24·12/28(12/25 휴장·주말 제외)
    h.base_etf_price_id = 1  # 고정 필드
    with pytest.raises(LedgerViolation):
        db.flush()
    db.rollback()
    h = db.get(Hypothesis, h.id)

    # 판정일 ETF 종가 없음 → 보류(주식 표나 다른 날 값으로 대체 안 함)
    evaluation.evaluate_due(db, date(2026, 12, 28))
    assert evaluation.current_event(db, h.id, "short").outcome == "pending"
    row = _add(db, date(2026, 12, 28), base.close + 500, base.nav_x100 + 50_000, base.index_value_x100)
    evaluation.evaluate_due(db, date(2026, 12, 28))
    ev = evaluation.current_event(db, h.id, "short")
    assert ev.outcome == "hit" and ev.etf_price_id == row.id and ev.price_id is None and ev.close == row.close
    assert "ETF 종가" in ev.reason
    with pytest.raises(ValueError):  # 주식 공식 가격으로 ETF 가설 판정을 정정할 수 없음
        evaluation.correct_evaluation(db, ev.id, 1, "x")
    out = export_compat(db)
    j = next(x for x in out["hypotheses"] if x["id"] == h.uid)
    assert j["etf"] is True and j["baseEtfPriceId"] == base.id and j["basePriceId"] is None


def test_etf_hypothesis_rejections(calendar_2026):
    db = calendar_2026
    # ETF 검증 판 없음
    _etf(db)
    _fill(db, em.TRACKING_DAYS + 1)
    with pytest.raises(IssueRejected) as e:
        issue(db, _payload(db, 0), "t", today=TODAY)
    assert any("ETF 검증 판과 연결" in r for r in e.value.reasons)
    # 레버리지 → 차단 판이라 발행 불가
    bad = submit_etf_research(db, "069500", {"items": _items(db), "profile": {**PROFILE, "multiple": 2}}, "t")
    with pytest.raises(IssueRejected) as e:
        issue(db, _payload(db, bad.id), "t", today=TODAY)
    assert any("통과 상태가 아닙니다" in r for r in e.value.reasons)
    # 통과 판 뒤에 더 최근 판이 있으면 거부
    ok = submit_etf_research(db, "069500", {"items": _items(db), "profile": PROFILE}, "t")
    submit_etf_research(db, "069500", {"items": _items(db), "profile": {**PROFILE, "inverse": True}}, "t")
    with pytest.raises(IssueRejected) as e:
        issue(db, _payload(db, ok.id), "t", today=TODAY)
    assert any("더 최근 ETF 검증" in r for r in e.value.reasons)
    # 기업 검증 판 번호를 ETF에 붙여도 연결로 인정하지 않음
    stock_rv = _passed_research(db, "005930")
    with pytest.raises(IssueRejected) as e:
        issue(db, _payload(db, research_version_id=stock_rv.id), "t", today=TODAY)
    assert any("ETF 검증 판과 연결" in r for r in e.value.reasons)


def test_hypothesis_command_links_latest_etf_research(calendar_2026):
    db = calendar_2026
    rv, _ = _passed_etf(db)
    p = _payload(db)
    msg, _ = apply_command(db, "hypothesis.issue", {**p, "research_version_id": "latest"}, "ai:claude")
    h = db.query(Hypothesis).one()
    assert h.etf_research_version_id == rv.id and h.base_etf_price_id is not None and "발행" in msg
    # 기존 주식 경로는 그대로 (판 없음 → 거부)
    with pytest.raises(CommandError):
        apply_command(db, "hypothesis.issue", {**p, "code": "000660"}, "ai:claude")
