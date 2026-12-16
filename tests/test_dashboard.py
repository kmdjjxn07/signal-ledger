"""첫 화면 요약 카드(A안 대시보드): 기록된 자료로만 계산하고, 없으면 '확인 안 됨'으로 둔다."""
from __future__ import annotations

import json
from datetime import date

from tests.conftest import add_instrument, add_price


def test_index_cards_change_and_trading_value(calendar_2026):
    from app.services.dashboard import index_cards
    db = calendar_2026
    add_price(db, "IDX:KOSPI", date(2026, 12, 14), 500000, value=12_780_000_000_000, scale=100)
    add_price(db, "IDX:KOSPI", date(2026, 12, 15), 510000, value=17_036_000_000_000, scale=100)
    db.commit()
    kospi, kosdaq = index_cards(db, date(2026, 12, 16))
    assert kospi["value"] == "5,100.00"
    assert str(kospi["change"]) == "2.00"
    assert str(kospi["trading_value_jo"]) == "17.04"
    assert kosdaq["value"] is None and kosdaq["change"] is None  # 자료 없음 → 추측하지 않음


def test_research_progress_uses_latest_version_per_code(calendar_2026):
    from app.models import ResearchVersion
    from app.services.dashboard import research_progress
    from app.timeutil import utcnow
    db = calendar_2026
    add_instrument(db, "005930", "테스트전자")
    for n in (3, 7):
        db.add(ResearchVersion(code="005930", checked_at=utcnow(), items={}, status="관찰 보류",
                               fully_verified_items=n, created_by="test"))
    db.commit()
    p = research_progress(db)
    assert [(r["name"], r["verified"]) for r in p["items"]] == [("테스트전자", 7)]
    assert p["threshold"] == 7 and p["total_items"] == 9


def test_today_page_shows_dashboard(calendar_2026, tmp_path, monkeypatch):
    from fastapi.testclient import TestClient

    from app.main import create_static_app
    db = calendar_2026
    add_price(db, "IDX:KOSPI", date(2026, 12, 14), 500000, scale=100)
    add_price(db, "IDX:KOSPI", date(2026, 12, 15), 495000, scale=100)
    db.commit()
    (tmp_path / "candidates.json").write_text(json.dumps({"as_of": "2026-12-15", "candidates": [
        {"rank": 1, "code": "005930", "name": "테스트전자", "market": "KOSPI", "last_research": None}]}),
        encoding="utf-8")
    monkeypatch.setenv("SL_RESEARCH_DIR", str(tmp_path))
    html = TestClient(create_static_app()).get("/").text
    assert "4,950.00" in html and 'class="down"' in html  # 하락은 ▼ 기호 클래스
    assert "코스닥" in html and "확인 안 됨" in html
    assert "테스트전자" in html and "미조사" in html
    assert "심층검증 진행" in html
    assert "style=\"" not in html  # 로컬 화면 CSP(style-src self)가 인라인 스타일을 막음
