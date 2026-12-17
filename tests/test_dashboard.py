"""첫 화면 요약 카드(A안 대시보드): 기록된 자료로만 계산하고, 없으면 '확인 안 됨'으로 둔다."""
from __future__ import annotations

import json
from datetime import date, datetime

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


def test_next_schedule_uses_calendar_only(calendar_2026):
    """다음 예정 작업: 오늘 남은 일정 → 다음 거래일(휴장·주말 건너뜀) → 미등록 연도면 멈춤."""
    from app.models import CalendarYear
    from app.services.dashboard import next_schedule
    from app.timeutil import KST
    db = calendar_2026
    # 12/24(목) 17:00 → 오늘 남은 일정 없음, 12/25 휴장 → 12/28(월)
    up = next_schedule(db, datetime(2026, 12, 24, 17, 0, tzinfo=KST))
    assert up["day"] == date(2026, 12, 28) and ("11:17", "AI 장중 뉴스 점검") in up["rows"]
    # 같은 날 오전이면 그날 남은 일정
    up = next_schedule(db, datetime(2026, 12, 24, 12, 0, tzinfo=KST))
    assert up["day"] == date(2026, 12, 24) and all(t > "12:00" for t, _ in up["rows"])
    # 내년 캘린더가 없으면 추측하지 않고 이유를 돌려줌
    db.delete(db.get(CalendarYear, 2027))
    db.commit()
    up = next_schedule(db, datetime(2026, 12, 30, 17, 0, tzinfo=KST))
    assert up["day"] is None and up["rows"] == [] and "2027-01-01" in up["note"]


def test_calendar_status_warns_in_december(calendar_2026):
    from app.models import CalendarYear
    from app.services.dashboard import calendar_status
    db = calendar_2026
    assert [c["ok"] for c in calendar_status(db, date(2026, 12, 17))] == [True, True]
    db.delete(db.get(CalendarYear, 2027))
    db.commit()
    dec = calendar_status(db, date(2026, 12, 17))
    assert dec[1] == {"year": 2027, "ok": False, "warn": True, "source_url": None}
    assert calendar_status(db, date(2026, 6, 1))[1]["warn"] is False  # 12월 전에는 경고 안 함


def test_status_page_shows_upcoming_and_calendar(calendar_2026):
    from fastapi.testclient import TestClient

    from app.main import create_static_app
    html = TestClient(create_static_app()).get("/status").text
    assert "다음 예정 작업" in html and "거래소 캘린더 등록" in html and "2027년" in html
    assert "style=\"" not in html
