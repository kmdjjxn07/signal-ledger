"""알림: 처음엔 현재 위치부터, 이후엔 새로 생긴 경고·모의투자 사건만."""
from datetime import date, datetime

from app.notify import collect, render
from app.services.alerts import add_alert
from tests.conftest import add_instrument


def test_notify_starts_from_now_then_reports_new(calendar_2026, monkeypatch):
    monkeypatch.setenv("GITHUB_REPOSITORY", "KmdJjxn07/signal-ledger")
    db = calendar_2026
    add_instrument(db, "005930", "삼성전자")
    add_alert(db, code="005930", kind="dart", severity="위험", title="과거 공시", url="https://dart.test/0",
              check="official", added_by="t", dedupe_key="old")
    assert collect(db) == []  # 처음 켜질 때 과거 기록은 보내지 않음
    add_alert(db, code="005930", kind="dart", severity="위험", title="주요사항보고서(유상증자결정)",
              url="https://dart.test/1", check="official", added_by="t", dedupe_key="new",
              published_date=date(2026, 11, 25))
    lines = collect(db, [{"file": "x.json", "ok": False, "error": "거부: 인용 불일치"}])
    assert len(lines) == 2 and "유상증자" in lines[0] and "삼성전자(005930)" in lines[0] and "x.json" in lines[1]
    assert collect(db) == []  # 같은 것은 다시 알리지 않음
    text = render(lines, datetime(2026, 11, 25, 4, 0))
    assert "2026-11-25 13:00 KST" in text and "https://kmdjjxn07.github.io/signal-ledger/" in text


def test_one_bad_paper_event_does_not_block_all_notifications(calendar_2026, monkeypatch):
    from app.models import PaperEvent
    from app.paper.lifecycle import register
    import app.notify as notify
    db = calendar_2026
    add_instrument(db, "005930", "삼성전자")
    collect(db)
    register(db, "실험", {"initial_capital": 1_000_000, "duration_trading_days": 5}, "owner:t")
    db.commit()
    assert db.query(PaperEvent).count() >= 1

    def boom(*a, **k):
        raise KeyError("quantity")
    monkeypatch.setattr(notify, "_paper_line", boom)
    add_alert(db, code="005930", kind="dart", severity="위험", title="새 공시", url="https://dart.test/2",
              check="official", added_by="t", dedupe_key="n2", published_date=date(2026, 11, 25))
    lines = collect(db)
    assert any("새 공시" in x for x in lines) and any("알림 문구를 만들지 못했어요" in x for x in lines)
    assert collect(db) == []
