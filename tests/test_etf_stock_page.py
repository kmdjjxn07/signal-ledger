"""ETF 종목 화면(E1~E8 표·괴리율·추적오차 막대). 합성 자료 — 실제 KRX·운용사 값이 아님."""
from fastapi.testclient import TestClient

from app.main import create_static_app
from app.services import etf_metrics as em
from app.services.etf_research import submit_etf_research
from app.web.pages import recorded_codes
from tests.test_etf_metrics import AS_OF, _fill
from tests.test_etf_research import PROFILE, _etf, _items


def _get(db, code="069500"):
    db.commit()
    return TestClient(create_static_app()).get(f"/stock/{code}")


def test_etf_stock_page_shows_checks_and_bars(calendar_2026):
    db = calendar_2026
    _etf(db)
    _fill(db, em.TRACKING_DAYS + 1)
    rv = submit_etf_research(db, "069500", {"items": _items(db), "profile": PROFILE}, "t")
    assert rv.status == "통과"
    assert "069500" in recorded_codes(db)  # ETF 검증 판만 있어도 공개 사이트에 종목 화면을 만든다
    r = _get(db)
    assert r.status_code == 200
    html = r.text
    assert "ETF 확인 항목 E1~E8" in html and f"최신 검증 판 #{rv.id}" in html
    for k in ("E1", "E2", "E3", "E4", "E5", "E6", "E7", "E8"):
        assert f"<b>{k}</b>" in html
    assert "날짜별 괴리율 막대" in html and 'class="limit"' in html  # 국내 기준선 ±0.5%
    assert "추적오차" in html and "기준 2%p" in html
    assert "KRX 공식 일별 ETF 종가" in html  # 주식 일별 자료 대신 ETF 공식 종가 차트
    assert "공식 일별 데이터가 2일 미만" not in html


def test_etf_stock_page_without_version_or_full_data_does_not_fill(calendar_2026):
    db = calendar_2026
    _etf(db)
    days = _fill(db, 5)  # 5거래일뿐 — 20일 괴리율·61일 추적오차 모두 자료 부족
    p = em.daily_premiums(db, "069500", AS_OF)
    assert len(p["days"]) == em.PREMIUM_DAYS and len(p["missing"]) == em.PREMIUM_DAYS - 5
    assert all(d["pct"] is None for d in p["days"] if d["date"] not in days)  # 없는 날은 채우지 않음
    html = _get(db).text
    assert "아직 이 ETF의 검증 판이 없습니다" in html
    assert "자료 없는 거래일 15일" in html and "빈칸으로 두었습니다" in html
    assert "판정 보류" in html and "기준선을 그리지 않았습니다" in html  # E1 미확인 → 괴리율 기준 없음
    assert 'class="limit"' not in html.split("추적오차(NAV")[0]


def test_non_etf_stock_page_unchanged(calendar_2026):
    from tests.conftest import add_instrument
    db = calendar_2026
    add_instrument(db, "005930")
    db.commit()
    html = TestClient(create_static_app()).get("/stock/005930").text
    assert "ETF 확인 항목" not in html and "KRX 공식 일별 종가·거래량" in html
