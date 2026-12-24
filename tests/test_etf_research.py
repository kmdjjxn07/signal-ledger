"""ETF 검증 판(E1~E8). 합성 자료 — 실제 KRX·운용사 값이 아님."""
import pytest

from app.commands import CommandError, apply_command
from app.models import ResearchVersion
from app.services import etf_metrics as em
from app.services.etf_research import ETF_ITEMS, submit_etf_research
from app.services.research import ResearchError
from tests.conftest import add_instrument, add_source
from tests.test_etf_metrics import AS_OF, _add, _fill

PROFILE = {"product": "ETF", "multiple": 1, "inverse": False, "replication": "physical",
           "futures_based": False, "underlying": "domestic"}


def _items(db, verified=True):
    return {k: {"conclusion": f"{k} 결론", "verified": verified,
                "source_ids": [add_source(db, "A").id, add_source(db, "A").id]} for k, _ in ETF_ITEMS}


def _etf(db, code="069500"):
    add_instrument(db, code, name="합성ETF", sector=None, etf=True)


def test_etf_research_passes_only_with_runner_computed_numbers(calendar_2026):
    db = calendar_2026
    _etf(db)
    _fill(db, em.TRACKING_DAYS + 1)
    rv = submit_etf_research(db, "069500", {"items": _items(db), "profile": PROFILE,
                                            # 제출자가 적은 숫자는 무시된다
                                            "numeric": {"E2": {"result": "fail"}}}, "t")
    assert rv.status == "통과", rv.failed_reasons
    assert rv.as_of == AS_OF and rv.numeric["E2"]["result"] == "pass" and rv.numeric["E7_auto"]["result"] == "pass"
    assert db.query(ResearchVersion).count() == 0  # 기업 9항목 판과 섞지 않음


def test_etf_research_holds_when_data_short(calendar_2026):
    db = calendar_2026
    _etf(db)
    _fill(db, em.PREMIUM_DAYS)  # 20거래일만 — 추적오차(61일) 계산 불가
    rv = submit_etf_research(db, "069500", {"items": _items(db), "profile": PROFILE}, "t")
    assert rv.status == "관찰 보류"
    assert any("E3" in r and "판정 보류" in r for r in rv.failed_reasons)
    assert any(x.startswith("E3") for x in rv.next_checks)  # 다음 확인 자동 기록
    # 자료가 아예 없으면 전부 보류(추측해서 채우지 않음)
    _etf(db, "102110")
    rv2 = submit_etf_research(db, "102110", {"items": _items(db), "profile": PROFILE}, "t")
    assert rv2.status == "관찰 보류" and rv2.as_of is None and rv2.numeric["E4"]["result"] == "insufficient"


def test_etf_research_blocks_leverage_inverse_synthetic(calendar_2026):
    db = calendar_2026
    _etf(db)
    _fill(db, em.TRACKING_DAYS + 1)
    for bad, word in (({"multiple": 2}, "배수"), ({"inverse": True}, "인버스"),
                      ({"replication": "synthetic"}, "합성"), ({"product": "ETN"}, "ETN")):
        rv = submit_etf_research(db, "069500", {"items": _items(db), "profile": {**PROFILE, **bad}}, "t")
        assert rv.status == "차단" and word in rv.failed_reasons[0]


def test_etf_research_e1_needs_full_profile_and_small_fund_fails_e7(calendar_2026):
    db = calendar_2026
    _etf(db)
    days = _fill(db, em.TRACKING_DAYS + 1)
    rv = submit_etf_research(db, "069500", {"items": _items(db), "profile": {**PROFILE, "underlying": None},
                                            "next_checks": ["투자설명서 확인"]}, "t")
    assert rv.status == "관찰 보류" and any("E1" in r and "underlying" in r for r in rv.failed_reasons)
    assert rv.numeric["E2"]["result"] == "insufficient"  # 국내/해외 모르면 괴리율 판정 보류
    last = db.query(em.EtfDailyPrice).filter(em.EtfDailyPrice.trading_date == days[-1]).one()
    fixed = _add(db, days[-1], last.close, last.nav_x100, last.index_value_x100, assets=3_000_000_000, tag="정정")
    fixed.supersedes_id = last.id
    rv2 = submit_etf_research(db, "069500", {"items": _items(db), "profile": PROFILE,
                                             "next_checks": ["운용사 공시 확인"]}, "t")
    assert rv2.status == "관찰 보류" and any("50억" in r for r in rv2.failed_reasons)


def test_etf_research_rejects_non_etf_and_command_routes_by_kind(calendar_2026):
    db = calendar_2026
    add_instrument(db, "005930")
    with pytest.raises(ResearchError):
        submit_etf_research(db, "005930", {"items": _items(db), "profile": PROFILE}, "t")
    _etf(db)
    _fill(db, em.TRACKING_DAYS + 1)
    msg, url = apply_command(db, "research.submit", {"kind": "etf", "code": "069500", "items": _items(db),
                                                      "profile": PROFILE}, "owner")
    assert "ETF 검증 판" in msg and "통과" in msg and url == "/research/069500"
    with pytest.raises(CommandError):  # 기업 경로는 여전히 ETF를 막음
        apply_command(db, "research.submit", {"code": "069500", "items": {}, "liquidity_ok": True,
                                              "next_checks": ["x"]}, "owner")
