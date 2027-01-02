"""
공개 모드(GitHub Actions + 공개 저장소) 검증.
- 공개 상태 파일에 로그인 정보·보유종목·원본 응답이 들어가지 않는가
- 상태 파일 왕복(저장→복원)이 기록과 해시 체인을 보존하는가, 같은 DB면 같은 파일이 나오는가
- 제출 파일(inbox)이 파일 단위로 전부 반영/전부 거부되는가, ref: 출처 참조, 허용되지 않은 명령 거부
- 편집기 모드: 화면 입력이 DB를 바꾸지 않고 제출 파일로만 저장되는가
- 공개 사이트에 폼·관리 화면·보유종목·비밀값이 없는가
"""
from __future__ import annotations

import json
import re
import sqlite3
from datetime import date, datetime
from pathlib import Path

import pytest

from tests.conftest import add_instrument, add_price, add_source

D = date(2026, 11, 24)
KEY = "x" * 43 + "="  # 시험용 Fernet 열쇠(32바이트 base64)


def _db_file() -> Path:
    from app.config import get_settings
    return Path(get_settings().database_url.split("///", 1)[1])


def _seed_private_and_public(db):
    from app.security import create_owner
    from app.services import holdings as holdings_svc
    from app.services.sources import store_raw
    add_instrument(db, "005930", "관찰전자")
    add_instrument(db, "000660", "비관찰반도체")
    add_instrument(db, "IDX:KOSPI", "코스피", market="INDEX")
    add_price(db, "005930", date(2026, 11, 23), 70_000)
    add_price(db, "000660", date(2026, 11, 23), 150_000)
    add_price(db, "IDX:KOSPI", date(2026, 11, 23), 250_000, scale=100)
    create_owner(db, "owner", "correct-horse-battery")
    h = holdings_svc.add_holding(db, "000660", None, "owner:t")
    holdings_svc.record_transaction(db, h, trade_date=date(2026, 11, 20), side="buy", quantity=3, unit_price=140_000,
                                    note=None, actor="owner:t")
    store_raw(db, "krx", "https://example.test/raw", '{"secret_body": "원본 응답"}')
    from app.services.research import submit_research
    from tests.conftest import research_items
    submit_research(db, "005930", {"items": research_items(db), "liquidity_ok": True, "red_flags": [],
                                   "next_checks": []}, "owner:t")
    db.commit()


def test_state_dump_excludes_private_rows_and_roundtrips(calendar_2026, tmp_path):
    from app.state import dump, restore, write_state
    db = calendar_2026
    _seed_private_and_public(db)
    files = dump(_db_file())
    text = "\n".join(files.values())
    for table in ("users", "user_sessions", "holdings", "holding_transactions", "raw_documents", "job_locks"):
        assert f'INSERT INTO "{table}"' not in text, table
        assert f"CREATE TABLE {table}" in files["ledger.sql"], table  # 스키마는 남김
    assert "correct-horse" not in text and "scrypt" not in text and "원본 응답" not in text
    prices = files.get("tables/official_prices/2026-11.sql", "")
    assert "'005930'" in prices and "'IDX:KOSPI'" in prices
    assert "'000660'" not in prices  # 기록이 없는 종목(=내 보유종목) 가격은 공개 상태에 남기지 않음

    state = tmp_path / "state"
    first = write_state(_db_file(), state, key=KEY)
    assert "ledger.sql" in first["changed"]
    assert write_state(_db_file(), state, key=KEY)["changed"] == []  # 같은 DB → 같은 파일(결정적)

    restored = tmp_path / "restored.db"
    restore(state, restored, KEY)
    con = sqlite3.connect(restored)
    try:
        assert con.execute("SELECT count(*) FROM users").fetchone()[0] == 0
        assert con.execute("SELECT count(*) FROM holdings").fetchone()[0] == 0
        assert con.execute("SELECT count(*) FROM research_versions").fetchone()[0] == 1
        assert con.execute("SELECT count(*) FROM sources").fetchone()[0] == \
            db.execute(__import__("sqlalchemy").text("SELECT count(*) FROM sources")).scalar()
    finally:
        con.close()


def test_scrub_removes_secret_values(calendar_2026, tmp_path):
    from app.services.audit import audit
    from app.state import write_state
    db = calendar_2026
    audit(db, "job:x", "provider.error", None, {"message": "failed with key ABCDEF123456 in url"})
    db.commit()
    write_state(_db_file(), tmp_path / "s", ["ABCDEF123456"])
    body = "\n".join(p.read_text(encoding="utf-8") for p in (tmp_path / "s").rglob("*.sql"))
    assert "ABCDEF123456" not in body and "[비밀값 가림]" in body


def test_paper_chain_survives_state_roundtrip(calendar_2026, tmp_path):
    from app import db as dbmod
    from app.paper.ledger import append_event, verify_chain
    from app.paper.lifecycle import register
    from app.state import restore, write_state
    db = calendar_2026
    exp = register(db, "왕복 실험", {"initial_capital": 1_000_000, "duration_trading_days": 5, "max_positions": 3,
                                    "max_position_bp": 3500, "cost_bps": 15}, "owner:t")
    db.commit()
    append_event(db, exp, "ops_error", {"message": "합성 운영 오류"}, datetime(2026, 11, 24, 1, 0), actor="server:engine",
                 idempotency_key="ops:test-1")
    db.commit()
    assert verify_chain(db, exp.id)[0]
    write_state(_db_file(), tmp_path / "state")
    restored = tmp_path / "r.db"
    restore(tmp_path / "state", restored)
    dbmod.configure(f"sqlite:///{restored.as_posix()}")
    s = dbmod.session_factory()()
    try:
        ok, msg = verify_chain(s, exp.id)
        assert ok, msg
    finally:
        s.close()



def test_paper_chain_kst_aware_time_survives_roundtrip(calendar_2026, tmp_path):
    """종가 체결처럼 KST 시각대가 붙은 시각으로 사건을 남겨도 저장·복원 뒤 체인이 맞아야 한다(12/21 '변조 의심' 오탐)."""
    from app import db as dbmod
    from app.paper.ledger import append_event, verify_chain
    from app.paper.lifecycle import register
    from app.state import restore, write_state
    from app.timeutil import KST
    db = calendar_2026
    exp = register(db, "KST 실험", {"initial_capital": 1_000_000, "duration_trading_days": 5, "max_positions": 3,
                                    "max_position_bp": 3500, "cost_bps": 15}, "owner:t")
    db.commit()
    ev = append_event(db, exp, "ops_error", {"message": "합성"}, datetime(2026, 12, 22, 8, 30, tzinfo=KST),
                      actor="server:engine", idempotency_key="ops:kst-1")
    db.commit()
    assert ev.at == datetime(2026, 12, 21, 23, 30)  # UTC로 맞춰 저장
    write_state(_db_file(), tmp_path / "state")
    restored = tmp_path / "r.db"
    restore(tmp_path / "state", restored)
    dbmod.configure(f"sqlite:///{restored.as_posix()}")
    s = dbmod.session_factory()()
    try:
        ok, msg = verify_chain(s, exp.id)
        assert ok and "예전" not in msg, msg
    finally:
        s.close()


def test_paper_chain_accepts_legacy_kst_hash_until_fix_deployed(calendar_2026):
    """옛 코드가 남긴 사건은 날짜와 상관없이(수정 반영이 늦어진 12/24 이후 포함) '저장값+KST' 해시도 인정하되,
    내용이 바뀌면 여전히 변조로 잡는다."""
    from app.models import PaperEvent
    from app.paper.ledger import _hash, verify_chain
    from app.paper.lifecycle import register
    from app.timeutil import KST
    db = calendar_2026
    exp = register(db, "예전 형식", {"initial_capital": 1_000_000, "duration_trading_days": 5, "max_positions": 3,
                                    "max_position_bp": 3500, "cost_bps": 15}, "owner:t")
    db.commit()
    last = db.query(PaperEvent).filter_by(experiment_id=exp.id).order_by(PaperEvent.seq.desc()).first()

    def legacy_insert(at, payload, seq, prev):
        h = _hash(prev, exp.id, seq, "ops_error", at.replace(tzinfo=KST), payload)
        db.execute(PaperEvent.__table__.insert().values(experiment_id=exp.id, seq=seq, type="ops_error", at=at,
                                                        payload=payload, prev_hash=prev, hash=h))
        db.commit()
        return h

    h = legacy_insert(datetime(2026, 12, 21, 8, 30), {"m": "예전"}, last.seq + 1, last.hash)
    ok, msg = verify_chain(db, exp.id)
    assert ok and "1건은 예전 시각 형식" in msg, msg
    legacy_insert(datetime(2026, 12, 24, 15, 30), {"m": "반영 전 옛 코드"}, last.seq + 2, h)
    ok, msg = verify_chain(db, exp.id)
    assert ok and "2건은 예전 시각 형식" in msg, msg
    db.execute(PaperEvent.__table__.update().where(PaperEvent.experiment_id == exp.id, PaperEvent.seq == last.seq + 1).values(payload={"m": "바뀜"}))
    db.commit()
    ok, msg = verify_chain(db, exp.id)
    assert not ok and "변조" in msg

# ---------------------------------------------------------------- 제출 파일

def _write_inbox(inbox: Path, name: str, commands: list[dict]) -> None:
    inbox.mkdir(parents=True, exist_ok=True)
    (inbox / name).write_text(json.dumps({"commands": commands}, ensure_ascii=False), encoding="utf-8")


def test_inbox_atomic_per_file_with_ref_sources(calendar_2026, tmp_path, monkeypatch):
    from app.ci import process_inbox
    from app.models import MacroRevision, Source
    inbox = tmp_path / "inbox"
    monkeypatch.setenv("SL_INBOX_DIR", str(inbox))
    db = calendar_2026
    src = {"url": "https://example.test/cpi", "title": "물가 발표", "provider": "통계청", "grade": "A",
           "checked_at": "2026-11-24T09:00"}
    macro = {"quarter_id": "2026Q4", "data_as_of": "2026-11-24", "reason": "최초", "facts": "f",
             "interpretation": "i", "risks": "r", "next_checks": "n"}
    _write_inbox(inbox, "20261124-01-ok.json", [
        {"kind": "source.add", "payload": {**src, "ref": "cpi-nov"}},
        {"kind": "macro.revision", "payload": {**macro, "source_ids": "ref:cpi-nov"}}])
    _write_inbox(inbox, "20261124-02-bad.json", [
        {"kind": "source.add", "payload": {**src, "url": "https://example.test/x", "ref": "should-not-exist"}},
        {"kind": "calendar.exception", "payload": {"day": "2026-12-24", "kind": "closure",
                                                   "source_url": "http://not-https.test"}}])
    _write_inbox(inbox, "20261124-03-holding.json", [{"kind": "holding.add", "payload": {"code": "005930"}}])
    (inbox / "20261124-04-broken.json").write_text("{not json", encoding="utf-8")

    results = process_inbox(inbox)
    assert [r["ok"] for r in results] == [True, False, False, False]
    assert "공지 URL" in results[1]["error"]
    assert "허용되지 않은" in results[2]["error"]
    db.expire_all()
    from sqlalchemy import select
    assert db.scalar(select(Source).where(Source.ref_key == "cpi-nov")) is not None
    assert db.scalar(select(Source).where(Source.ref_key == "should-not-exist")) is None  # 파일 전체 거부
    assert db.scalar(select(MacroRevision)) is not None
    assert list(inbox.glob("*.json")) == []  # 모두 처리 폴더로 이동
    assert len(list((inbox / "processed").glob("*.result.json"))) == 4

    # 같은 ref 이름을 다른 주소에 쓰면 거부, 같은 주소면 기존 출처를 그대로 씀(AI 재실행 대비)
    _write_inbox(inbox, "20261124-05-dup.json", [{"kind": "source.add",
                                                  "payload": {**src, "url": "https://example.test/other", "ref": "cpi-nov"}}])
    assert process_inbox(inbox)[0]["ok"] is False
    _write_inbox(inbox, "20261124-06-same.json", [{"kind": "source.add", "payload": {**src, "ref": "cpi-nov"}}])
    r = process_inbox(inbox)[0]
    assert r["ok"] is True and "이미" in r["messages"][0]


def test_unknown_ref_rejected(calendar_2026):
    from app.commands import CommandError, resolve_source_ids
    with pytest.raises(CommandError):
        resolve_source_ids(calendar_2026, "ref:none")
    with pytest.raises(CommandError):
        resolve_source_ids(calendar_2026, "abc")
    s = add_source(calendar_2026)
    assert resolve_source_ids(calendar_2026, f"{s.id}") == [s.id]


# ---------------------------------------------------------------- 편집기 모드

@pytest.fixture()
def editor_client(calendar_2026, monkeypatch, tmp_path):
    from fastapi.testclient import TestClient

    from app.main import app
    from app.security import create_owner
    monkeypatch.setenv("SL_MODE", "editor")
    monkeypatch.setenv("SL_INBOX_DIR", str(tmp_path / "inbox"))
    create_owner(calendar_2026, "owner", "correct-horse-battery")
    calendar_2026.commit()
    return TestClient(app, base_url="http://testserver")


def test_editor_mode_queues_instead_of_writing(editor_client, calendar_2026, tmp_path):
    from sqlalchemy import func, select

    from app.models import Experiment, Source
    from tests.test_jobs_web_portability import login
    csrf = login(editor_client)
    r = editor_client.post("/admin/sources", data={"csrf_token": csrf, "url": "https://example.test/a", "title": "t",
                                                   "provider": "p", "grade": "A", "checked_at": "2026-11-24T09:00",
                                                   "ref": "a1"}, follow_redirects=False)
    assert r.status_code == 303 and "/admin/inbox" in r.headers["location"]
    # 대기 중인 제출 파일의 ref를 다음 입력의 미리 검사에서 쓸 수 있다
    r = editor_client.post("/admin/macro", data={"csrf_token": csrf, "quarter_id": "2026Q4", "data_as_of": "2026-11-24",
                                                 "reason": "최초", "facts": "f", "interpretation": "i", "risks": "r",
                                                 "next_checks": "n", "source_ids": "ref:a1"}, follow_redirects=False)
    assert "/admin/inbox" in r.headers["location"], r.headers["location"]
    # 미리 검사 실패 → 제출 파일을 만들지 않음
    r = editor_client.post("/admin/experiments", data={"csrf_token": csrf, "name": "", "initial_capital": "x"},
                           follow_redirects=False)
    assert "ok=0" in r.headers["location"]
    calendar_2026.expire_all()
    assert calendar_2026.scalar(select(func.count()).select_from(Source)) == 0
    assert calendar_2026.scalar(select(func.count()).select_from(Experiment)) == 0
    files = sorted((tmp_path / "inbox").glob("*.json"))
    assert len(files) == 2
    assert json.loads(files[0].read_text(encoding="utf-8"))["commands"][0]["kind"] == "source.add"
    page = editor_client.get("/admin/inbox")
    assert page.status_code == 200 and "source.add" in page.text and "편집기 모드" in page.text
    # 공개 원장을 바꾸는 작업은 편집기 모드에서 막힌다
    r = editor_client.post("/admin/jobs/run", data={"csrf_token": csrf, "job": "close"}, follow_redirects=False)
    assert "ok=0" in r.headers["location"]


def test_direct_mode_still_applies(calendar_2026, monkeypatch):
    from fastapi.testclient import TestClient
    from sqlalchemy import select

    from app.main import app
    from app.models import Source
    from app.security import create_owner
    from tests.test_jobs_web_portability import login
    monkeypatch.delenv("SL_MODE", raising=False)
    create_owner(calendar_2026, "owner", "correct-horse-battery")
    calendar_2026.commit()
    c = TestClient(app, base_url="http://testserver")
    csrf = login(c)
    r = c.post("/admin/sources", data={"csrf_token": csrf, "url": "https://example.test/a", "title": "t", "provider": "p",
                                       "grade": "B", "checked_at": "2026-11-24T09:00", "ref": "d1"},
               follow_redirects=False)
    assert "ok=1" in r.headers["location"]
    calendar_2026.expire_all()
    assert calendar_2026.scalar(select(Source).where(Source.ref_key == "d1")).grade == "B"


# ---------------------------------------------------------------- 공개 사이트

def test_static_site_has_no_private_or_write_elements(calendar_2026, tmp_path, monkeypatch):
    from app.site import build_site
    monkeypatch.setenv("KRX_API_KEY", "SUPER-SECRET-KRX")
    _seed_private_and_public(calendar_2026)
    out = tmp_path / "site"
    rep = build_site(out)
    assert rep["pages"] >= 10
    assert (out / "research" / "005930" / "index.html").exists()
    assert (out / "stock" / "005930" / "index.html").exists()
    assert not (out / "stock" / "000660").exists()  # 보유종목만 있는 종목은 화면을 만들지 않음
    assert not (out / "holdings").exists() and not (out / "admin").exists()
    for f in out.rglob("*.html"):
        html = f.read_text(encoding="utf-8")
        for bad in ("<form", "/admin", "/holdings", "csrf_token", "SUPER-SECRET-KRX", "비관찰반도체", "로그아웃"):
            assert bad not in html, (f, bad)
        assert re.search(r'href="/(?!/)', html) is None, f  # 절대경로 링크 없음(어느 주소에서도 동작)
        if f.name == "index.html":
            assert "투자 권유가 아니며" in html  # 모든 화면 면책 문구
    export = json.loads((out / "export.json").read_text(encoding="utf-8"))
    assert "updatedAt" not in export and "holdings" not in json.dumps(export).lower()
    # 두 번째 생성은 바뀐 파일이 없어야 한다(불필요한 배포·커밋 방지)
    assert build_site(out)["changed"] == 0


def test_static_app_refuses_private_paths(calendar_2026):
    from fastapi.testclient import TestClient

    from app.main import create_static_app
    c = TestClient(create_static_app())
    for path in ("/holdings", "/admin", "/admin/inbox", "/api/quote/005930", "/login", "/logout"):
        assert c.get(path).status_code == 404, path
    assert c.post("/admin/sources").status_code == 404
    assert c.get("/status").status_code == 200


# ---------------------------------------------------------------- 공급자 자료 암호화(KRX 약관: 제3자 제공 금지)

def test_provider_tables_encrypted_in_public_state(calendar_2026, tmp_path):
    from app.state import StateKeyError, restore, write_state
    from app.models import EtfDailyPrice
    db = calendar_2026
    _seed_private_and_public(db)
    db.add(EtfDailyPrice(code="069500", trading_date=date(2026, 11, 23), name="관찰ETF", close=35_000,
                         nav_x100=3_501_234, provider="krx", raw_sha256="e" * 64))
    db.commit()
    state = tmp_path / "state"
    with pytest.raises(StateKeyError):
        write_state(_db_file(), state)  # 열쇠 없이 공급자 자료를 평문으로 쓰지 않음
    assert not state.exists() or not any(state.rglob("*"))
    rep = write_state(_db_file(), state, key=KEY)
    assert rep["encrypted"] >= 2
    enc = sorted(p.relative_to(state).as_posix() for p in state.rglob("*.enc"))
    assert "tables/instruments/all.sql.enc" in enc and "tables/official_prices/2026-11.sql.enc" in enc
    assert "tables/etf_daily_prices/2026-11.sql.enc" in enc
    public_text = "\n".join(p.read_text(encoding="utf-8") for p in state.rglob("*") if p.is_file())
    for leaked in ("관찰전자", "INSERT INTO \"official_prices\"", "INSERT INTO \"instruments\"",
                   "INSERT INTO \"etf_daily_prices\"", "관찰ETF"):
        assert leaked not in public_text, leaked
    # 가격 70000은 단독 숫자로만 확인(해시·시각의 마이크로초 '…870000' 같은 우연한 일치로 가끔 실패하던 것 수정)
    assert not re.search(r"(?<![\w.])70000(?!\w)", public_text)
    assert not list(state.rglob("official_prices/*.sql"))  # 평문 파일 없음
    with pytest.raises(StateKeyError):
        restore(state, tmp_path / "nokey.db")
    with pytest.raises(StateKeyError):
        restore(state, tmp_path / "wrong.db", "y" * 43 + "=")
    restore(state, tmp_path / "ok.db", KEY)
    con = sqlite3.connect(tmp_path / "ok.db")
    try:
        assert con.execute("SELECT close FROM official_prices WHERE code='005930'").fetchone()[0] == 70_000
        assert con.execute("SELECT name FROM instruments WHERE code='005930'").fetchone()[0] == "관찰전자"
    finally:
        con.close()
    assert write_state(_db_file(), state, key=KEY)["changed"] == []  # 암호문도 내용이 같으면 다시 쓰지 않음


def test_ci_refuses_krx_without_state_key(monkeypatch, capsys):
    from app.ci import main
    monkeypatch.setenv("KRX_API_KEY", "some-krx-key")
    monkeypatch.delenv("SL_STATE_KEY", raising=False)
    assert main(["run", "--skip-jobs"]) == 1
    assert "SL_STATE_KEY" in capsys.readouterr().out


def test_gen_key_is_usable():
    from app.state import decrypt_text, encrypt_text, generate_key
    k = generate_key()
    assert decrypt_text(encrypt_text("안녕", k), k) == "안녕"


def test_pre_brief_catches_up_previous_official_day(calendar_2026, monkeypatch):
    """마감 작업 때 KRX 자료가 미발표였으면 다음 개장 전 작업이 직전 거래일 자료를 다시 받는다."""
    from app import jobs
    from app.services import market_data
    calls = []
    monkeypatch.setenv("KRX_API_KEY", "k")
    monkeypatch.setattr(market_data, "sync_official_daily", lambda db, d: calls.append(d) or {"results": {"x": "ok"}})
    out = jobs.catch_up_previous_official(calendar_2026, date(2026, 11, 24))
    assert out["result"] == "synced" and calls[0] == date(2026, 11, 23) and len(calls) == 5  # 자료가 하나도 없으면 5거래일까지
    add_instrument(calendar_2026, "IDX:KOSPI", "코스피", market="INDEX")
    add_price(calendar_2026, "IDX:KOSPI", date(2026, 11, 23), 250_000, scale=100)
    from app.services.market_data import mark_full_day
    mark_full_day(calendar_2026, date(2026, 11, 23))
    calls.clear()
    assert jobs.catch_up_previous_official(calendar_2026, date(2026, 11, 24))["result"] == "ok" and calls == []
    monkeypatch.delenv("KRX_API_KEY")
    assert jobs.catch_up_previous_official(calendar_2026, date(2026, 11, 24))["result"] == "skipped"


# ---------------------------------------------------------------- AI(Claude) 자동 조사 제출

def _ai_item(conclusion: str, sources: list[str], quotes: dict[str, str] | None = None, verified: bool = True) -> dict:
    return {"conclusion": conclusion, "verified": verified, "source_ids": ", ".join(sources),
            "evidence": [{"source": s, "quote": q} for s, q in (quotes or {}).items()]}


def _ai_sources():
    base = {"provider": "제공처", "checked_at": "2026-11-27T09:00"}
    return [
        {"kind": "source.add", "payload": {**base, "url": "https://ir.example.com/3q", "title": "회사 IR", "grade": "A",
                                           "is_company_claim": True, "origin_key": "co-3q", "ref": "co-3q"}},
        {"kind": "source.add", "payload": {**base, "url": "https://research.example.com/dram", "title": "점유율 리포트",
                                           "grade": "A", "origin_key": "res-dram", "ref": "res-dram"}},
        {"kind": "source.add", "payload": {**base, "url": "https://news.example.com/a", "title": "기사", "grade": "C",
                                           "origin_key": "news-a", "ref": "news-a"}},
    ]


PAGES = {
    "https://ir.example.com/3q": ("ok", "<html><p>3분기 매출은 195.3조원, 영업이익은 107.4조원입니다.</p></html>"),
    "https://research.example.com/dram": ("ok", "<p>Samsung led the DRAM market with a 38% share.</p>"),
    "https://news.example.com/a": ("unreachable", ""),
}


@pytest.fixture()
def fake_pages():
    from app.providers import quotecheck
    quotecheck.set_checker_factory(lambda: quotecheck.QuoteChecker(lambda url: PAGES.get(url, ("unreachable", ""))))
    yield
    quotecheck.set_checker_factory(quotecheck.QuoteChecker)


def test_ai_research_submission_checks_quotes_and_labels(calendar_2026, tmp_path, monkeypatch, fake_pages):
    from sqlalchemy import select

    from app.ci import process_inbox
    from app.models import ResearchVersion, Source
    from app.services.research import ITEMS
    inbox = tmp_path / "inbox"
    db = calendar_2026
    add_instrument(db, "005930", "관찰전자")
    db.commit()
    good = _ai_item("메모리가 이익 대부분을 낸다.", ["ref:co-3q", "ref:res-dram"],
                    {"ref:co-3q": "3분기 매출은 195.3조원, 영업이익은 107.4조원입니다.",
                     "ref:res-dram": "Samsung led the DRAM market with a 38% share."})
    fake = _ai_item("지어낸 근거.", ["ref:co-3q", "ref:res-dram"],
                    {"ref:co-3q": "3분기 매출은 300조원을 기록했습니다.",
                     "ref:res-dram": "Samsung led the DRAM market with a 38% share."})
    unchecked = _ai_item("뉴스만 있고 대조 안 됨.", ["ref:news-a", "ref:co-3q"],
                         {"ref:news-a": "대조할 수 없는 기사 문장입니다.", "ref:co-3q": "다른 문장이라서 없습니다요."})
    items = {k: good for k, _ in ITEMS}
    items["competitors"] = fake
    items["news"] = unchecked
    research = {"kind": "research.submit", "payload": {"code": "005930", "items": items, "liquidity_ok": True,
                                                       "red_flags": [], "next_checks": ["4분기 실적 발표"]}}
    inbox.mkdir()
    (inbox / "20261127-160000-000001-ai.json").write_text(json.dumps(
        {"author": "claude", "commands": [*_ai_sources(), research]}, ensure_ascii=False), encoding="utf-8")
    (inbox / "20261127-160000-000002-ai-bad.json").write_text(json.dumps(
        {"author": "claude", "commands": [{"kind": "schedule.set", "payload": {"pre_brief_time": "08:00"}}]}),
        encoding="utf-8")
    r1, r2 = process_inbox(inbox)
    assert r1["ok"] and r1["author"] == "AI(Claude)", r1
    assert not r2["ok"] and "AI 제출에서는 허용되지 않은 명령" in r2["error"]
    db.expire_all()
    rv = db.scalar(select(ResearchVersion))
    assert rv.created_by == "ai:claude"
    assert rv.items["revenue_model"]["fully_verified"]
    assert {e["check"] for e in rv.items["revenue_model"]["evidence"]} == {"verified"}
    assert "원문에서 확인되지 않음" in rv.items["competitors"]["reason"]   # 지어낸 인용 → 실패
    assert "자동 대조된 인용이 하나도 없음" in rv.items["news"]["reason"]  # 대조 불가만 있음 → 실패
    assert rv.fully_verified_items == 7 and rv.status == "관찰 보류"
    assert rv.liquidity_ok is False  # 유동성은 AI가 아니라 시스템이 KRX 거래대금으로 판정(가격 없음 → 미확인)
    res = db.scalar(select(Source).where(Source.ref_key == "res-dram"))
    assert res.grade == "B" and res.added_by == "ai:claude"  # 공식기관이 아닌 곳에 A 불가
    assert db.scalar(select(Source).where(Source.ref_key == "co-3q")).grade == "A"  # 기업 공식자료는 A 허용


def test_auto_liquidity_uses_official_trading_value(calendar_2026):
    from app.commands import auto_liquidity
    db = calendar_2026
    add_instrument(db, "005930", "관찰전자")
    add_instrument(db, "000001", "거래적은회사")
    add_price(db, "005930", date(2026, 11, 23), 70_000, value=5_000_000_000)
    add_price(db, "000001", date(2026, 11, 23), 1_000, value=10_000_000)
    db.commit()
    assert auto_liquidity(db, "005930") is True
    assert auto_liquidity(db, "000001") is False
    assert auto_liquidity(db, "000002") is False  # 가격 없음


def test_candidates_list_has_no_numbers(calendar_2026, tmp_path):
    from app.ci import build_candidates, write_candidates
    db = calendar_2026
    for code, name, tv in (("005930", "관찰전자", 9_000_000_000), ("000660", "다른반도체", 5_000_000_000),
                           ("999999", "작은회사", 1_000)):
        add_instrument(db, code, name)
        add_price(db, code, date(2026, 11, 23), 70_000, value=tv)
    add_instrument(db, "IDX:KOSPI", "코스피", market="INDEX")
    add_price(db, "IDX:KOSPI", date(2026, 11, 23), 250_000, scale=100)
    db.commit()
    data = build_candidates(top_n=2)
    assert data["as_of"] == "2026-11-23"
    assert [c["code"] for c in data["candidates"]] == ["005930", "000660"]
    text = json.dumps(data, ensure_ascii=False)
    for n in ("9000000000", "70000", "5000000000"):
        assert n not in text
    assert write_candidates(tmp_path, min_rows=2) is True and write_candidates(tmp_path, min_rows=2) is False


def test_candidates_not_overwritten_without_full_market_data(calendar_2026, tmp_path):
    """공개 상태에는 기록 종목 가격만 남으므로, 전체 시장 자료가 없는 실행에서는 기존 목록을 그대로 둔다."""
    from app.ci import write_candidates
    db = calendar_2026
    (tmp_path / "candidates.json").write_text('{"as_of": "2026-11-20", "candidates": [{"code": "x"}]}',
                                             encoding="utf-8")
    add_instrument(db, "005930", "관찰전자")
    add_price(db, "005930", date(2026, 11, 23), 70_000)  # 기록 종목 1개뿐(전체 시장 아님)
    db.commit()
    assert write_candidates(tmp_path, min_rows=500) is False
    assert '"code": "x"' in (tmp_path / "candidates.json").read_text(encoding="utf-8")


def test_auto_liquidity_fetches_previous_day_for_new_code(calendar_2026, monkeypatch):
    from app import commands
    from app.services import market_data
    db = calendar_2026
    add_instrument(db, "000001", "처음보는회사")
    db.commit()
    calls = []

    def fake_sync(sdb, d):
        calls.append(d)
        add_price(sdb, "000001", d, 1_000, value=3_000_000_000)
        return {"results": {}}
    monkeypatch.setenv("KRX_API_KEY", "k")
    monkeypatch.setattr(market_data, "sync_official_daily", fake_sync)
    monkeypatch.setattr(commands, "_SYNCED_FOR_LIQUIDITY", set())
    from app import timeutil
    monkeypatch.setattr(timeutil, "today_kst", lambda: date(2026, 11, 24))
    assert commands.auto_liquidity(db, "000001") is True
    assert calls == [date(2026, 11, 23)]


def test_auto_liquidity_walks_back_when_previous_day_unpublished(calendar_2026, monkeypatch):
    """직전 거래일 자료가 아직 미발표(주말 실행 등)면 그 전 거래일 자료로 판정한다."""
    from app import commands, timeutil
    from app.services import market_data
    db = calendar_2026
    add_instrument(db, "000001", "처음보는회사")
    db.commit()
    calls = []

    def fake_sync(sdb, d):
        calls.append(d)
        if d == date(2026, 11, 20):  # 11/23은 미발표, 11/20만 있음
            add_price(sdb, "000001", d, 1_000, value=3_000_000_000)
        return {"results": {}}
    monkeypatch.setenv("KRX_API_KEY", "k")
    monkeypatch.setattr(market_data, "sync_official_daily", fake_sync)
    monkeypatch.setattr(commands, "_SYNCED_FOR_LIQUIDITY", set())
    monkeypatch.setattr(timeutil, "today_kst", lambda: date(2026, 11, 24))
    assert commands.auto_liquidity(db, "000001") is True
    assert calls == [date(2026, 11, 23), date(2026, 11, 20)]


def test_catch_up_fills_multiple_missing_days(calendar_2026, monkeypatch):
    from app import jobs
    from app.services import market_data
    db = calendar_2026
    add_instrument(db, "IDX:KOSPI", "코스피", market="INDEX")
    add_price(db, "IDX:KOSPI", date(2026, 11, 19), 250_000, scale=100)
    from app.services.market_data import mark_full_day
    mark_full_day(db, date(2026, 11, 19))
    db.commit()
    calls = []
    monkeypatch.setenv("KRX_API_KEY", "k")
    monkeypatch.setattr(market_data, "sync_official_daily", lambda sdb, d: calls.append(d) or {"results": {}})
    out = jobs.catch_up_previous_official(db, date(2026, 11, 24))
    assert out["result"] == "synced"
    assert calls == [date(2026, 11, 23), date(2026, 11, 20)]  # 11/19는 이미 있음 → 거기서 멈춤


def test_collect_flows_stores_provisional_then_confirmed(calendar_2026, monkeypatch):
    from datetime import datetime

    from sqlalchemy import select

    from app.models import InvestorFlow
    from app.providers import flows as fl
    from app.providers.base import ProviderResult, PStatus
    from app.services import flows as svc
    from app.timeutil import KST
    db = calendar_2026
    d = date(2026, 11, 24)

    class Fake(fl.FlowProvider):
        name, grade = "kis", "B"

        def __init__(self):
            self.q = 100

        def fetch_estimate(self, code, day, now):
            return ProviderResult(PStatus.OK, data=[{"code": code, "trading_date": day, "checked_at": now,
                                                     "scope": "KIS_ESTIMATE", "investor_type": "foreign",
                                                     "net_qty": self.q, "unit": "SHARES", "is_provisional": True,
                                                     "raw_sha256": "h" * 64}])

        def fetch_confirmed(self, code, day, now):
            return ProviderResult(PStatus.OK, data=[{"code": code, "trading_date": day, "checked_at": now,
                                                     "scope": "KRX_REGULAR", "investor_type": "foreign",
                                                     "net_qty": 90, "unit": "SHARES", "is_provisional": False,
                                                     "raw_sha256": "c" * 64}])
    fake = Fake()
    monkeypatch.setattr(svc, "get_flow_provider", lambda: fake)
    early = datetime(2026, 11, 24, 9, 10, tzinfo=KST)
    assert svc.collect_flows(db, ["005930"], d, early, confirmed=False)["result"] == "skipped"  # 09:30 전
    t = datetime(2026, 11, 24, 10, 5, tzinfo=KST)
    svc.collect_flows(db, ["005930"], d, t, confirmed=False)
    svc.collect_flows(db, ["005930"], d, t, confirmed=False)  # 같은 값 → 다시 저장 안 함
    fake.q = 250
    svc.collect_flows(db, ["005930"], d, t, confirmed=False)
    svc.collect_flows(db, ["005930"], d, datetime(2026, 11, 24, 16, 0, tzinfo=KST), confirmed=True)
    db.commit()
    rows = db.scalars(select(InvestorFlow).order_by(InvestorFlow.id)).all()
    assert [(r.scope, r.net_qty, r.is_provisional) for r in rows] == [
        ("KIS_ESTIMATE", 100, True), ("KIS_ESTIMATE", 250, True), ("KRX_REGULAR", 90, False)]


def test_investor_flows_are_encrypted_in_public_state(calendar_2026, tmp_path):
    from app.models import InvestorFlow
    from app.state import write_state
    db = calendar_2026
    db.add(InvestorFlow(code="005930", trading_date=date(2026, 11, 24), checked_at=datetime(2026, 11, 24, 1),
                        scope="KIS_ESTIMATE", investor_type="foreign", net_qty=123456789, unit="SHARES",
                        provider="kis", grade="B", is_provisional=True, raw_sha256="h" * 64))
    db.commit()
    write_state(_db_file(), tmp_path / "s", key=KEY)
    body = "\n".join(p.read_text(encoding="utf-8") for p in (tmp_path / "s").rglob("*") if p.is_file())
    assert "123456789" not in body and (tmp_path / "s/tables/investor_flows/all.sql.enc").exists()


def test_catch_up_refetches_day_with_index_only(calendar_2026, monkeypatch):
    """지수만 받고 종목 자료가 시간 초과로 빠진 날은 완료로 보지 않고 다시 받는다(2026-12-14 실제 사례)."""
    from app import jobs
    from app.services import market_data
    db = calendar_2026
    add_instrument(db, "IDX:KOSPI", "코스피", market="INDEX")
    add_price(db, "IDX:KOSPI", date(2026, 11, 23), 250_000, scale=100)  # 지수만 있음, 전체 종목 완료 표시 없음
    db.commit()
    calls = []
    monkeypatch.setenv("KRX_API_KEY", "k")
    monkeypatch.setattr(market_data, "sync_official_daily", lambda sdb, d: calls.append(d) or {"results": {}})
    jobs.catch_up_previous_official(db, date(2026, 11, 24), lookback=1)
    assert calls == [date(2026, 11, 23)]


def test_ai_alert_raise_checks_quote_and_downgrades_unverified(calendar_2026, fake_pages):
    """AI 장중 뉴스 경고: 인용이 원문에 있으면 그대로, 원문을 못 받으면 '주의'로 낮추고, 없는 인용이면 거절."""
    from app.commands import AI_ACTOR, CommandError, apply_command
    from app.models import Alert
    db = calendar_2026
    add_instrument(db, "005930", "삼성전자")
    base = {"code": "005930", "severity": "위험", "title": "3분기 실적 관련 보도"}
    apply_command(db, "alert.raise", {**base, "url": "https://ir.example.com/3q",
                                      "quote": "3분기 매출은 195.3조원"}, AI_ACTOR)
    apply_command(db, "alert.raise", {**base, "url": "https://news.example.com/a", "quote": "임의의 기사 문장입니다"},
                  AI_ACTOR)
    rows = {a.url: a for a in db.query(Alert)}
    assert rows["https://ir.example.com/3q"].severity == "위험" and rows["https://ir.example.com/3q"].check == "verified"
    assert rows["https://news.example.com/a"].severity == "주의"
    with pytest.raises(CommandError):
        apply_command(db, "alert.raise", {**base, "url": "https://research.example.com/dram",
                                          "quote": "Samsung lost the DRAM market"}, AI_ACTOR)
    with pytest.raises(CommandError):
        apply_command(db, "alert.raise", {**base, "url": "https://ir.example.com/3q"}, AI_ACTOR)  # 인용 없음
    msg, _ = apply_command(db, "alert.raise", {**base, "url": "https://ir.example.com/3q",
                                               "quote": "3분기 매출은 195.3조원"}, AI_ACTOR)
    assert "이미" in msg and db.query(Alert).count() == 2


def test_krx_network_error_skips_remaining_calls(calendar_2026):
    """KRX 호출이 재시도까지 시간 초과면 같은 실행에서 나머지 호출을 기다리지 않는다(2026-12-18: 12분 지연)."""
    from app.providers.base import ProviderResult, PStatus
    from app.services.market_data import sync_official_daily

    class Down:
        calls = 0

        def stock_daily(self, market, d):
            Down.calls += 1
            return ProviderResult(PStatus.NETWORK_ERROR, detail="시간 초과")

        index_daily = stock_daily

    out = sync_official_daily(calendar_2026, date(2026, 11, 23), provider=Down())
    assert Down.calls == 1
    assert out["results"]["stock_daily:KOSPI"] == "network_error"
    assert out["results"]["index_daily:KOSDAQ"] == "skipped_network"


def test_catch_up_stops_on_network_error_and_etf_probe_skipped(calendar_2026, monkeypatch):
    from app import jobs
    from app.services import market_data
    calls = []
    monkeypatch.setenv("KRX_API_KEY", "k")
    monkeypatch.setattr(market_data, "sync_official_daily",
                        lambda db, d: calls.append(d) or {"results": {"stock_daily:KOSPI": "network_error"}})
    out = jobs.catch_up_previous_official(calendar_2026, date(2026, 11, 24))
    assert calls == [date(2026, 11, 23)]  # 더 이전 날짜는 다음 실행에서
    assert jobs._catch_up_network_down(out)


def test_official_retry_slot_only_after_pre_brief_and_when_missing(calendar_2026, monkeypatch):
    from datetime import datetime

    from app import jobs
    from app.models import JobRun
    from app.services.market_data import mark_full_day
    from app.timeutil import KST
    db = calendar_2026
    at = datetime(2026, 11, 24, 11, 5, tzinfo=KST)
    names = lambda: [s for s, _ in jobs.due_slots(db, at)]  # noqa: E731
    monkeypatch.delenv("KRX_API_KEY", raising=False)
    assert "official_retry" not in names()
    monkeypatch.setenv("KRX_API_KEY", "k")
    assert "official_retry" not in names()  # 개장 전 작업이 아직 안 돌았음
    db.add(JobRun(job_name="pre_brief", slot_key="2026-11-24", status="succeeded", attempts=1))
    db.commit()
    assert ("official_retry", "2026-11-24T11:00") in jobs.due_slots(db, at)
    add_instrument(db, "IDX:KOSPI", "코스피", market="INDEX")
    add_price(db, "IDX:KOSPI", date(2026, 11, 23), 250_000, scale=100)
    mark_full_day(db, date(2026, 11, 23))
    db.commit()
    assert "official_retry" not in names()  # 자료가 들어오면 더 시도하지 않음


def test_official_retry_job_publishes_late_brief_after_data(calendar_2026, monkeypatch):
    from datetime import datetime

    from app import jobs
    from app.services import briefings, evaluation
    from app.timeutil import KST
    monkeypatch.setenv("KRX_API_KEY", "k")
    state = {"missing": True}
    monkeypatch.setattr(jobs, "catch_up_previous_official", lambda db, d: {"result": "synced", "days": []})
    monkeypatch.setattr(jobs, "previous_official_missing", lambda db, d: state["missing"])
    monkeypatch.setattr(jobs, "fill_pending_close_orders", lambda db, now: {})
    monkeypatch.setattr(briefings, "late_close_brief", lambda db, d: {"result": "published"})
    monkeypatch.setattr(evaluation, "evaluate_due", lambda db, d: {"hit": 0})
    now = datetime(2026, 11, 24, 11, 5, tzinfo=KST)
    out = jobs._job_official_retry(calendar_2026, date(2026, 11, 24), now)
    assert "late_close_brief" not in out
    state["missing"] = False
    out = jobs._job_official_retry(calendar_2026, date(2026, 11, 24), now)
    assert out["late_close_brief"]["result"] == "published"


def test_official_retry_reprobes_etf_only_when_pre_brief_probe_inconclusive(calendar_2026, monkeypatch):
    from datetime import datetime

    from app import jobs
    from app.models import JobRun
    from app.services import briefings, evaluation
    from app.timeutil import KST
    db = calendar_2026
    monkeypatch.setenv("KRX_API_KEY", "k")
    probes = []
    monkeypatch.setattr(jobs, "catch_up_previous_official", lambda db, d: {"result": "synced", "days": []})
    monkeypatch.setattr(jobs, "previous_official_missing", lambda db, d: False)
    monkeypatch.setattr(jobs, "fill_pending_close_orders", lambda db, now: {})
    monkeypatch.setattr(jobs, "probe_etf_daily", lambda db, d: probes.append(d) or {"result": "ok"})
    monkeypatch.setattr(briefings, "late_close_brief", lambda db, d: {"result": "published"})
    monkeypatch.setattr(evaluation, "evaluate_due", lambda db, d: {"hit": 0})
    now = datetime(2026, 11, 24, 11, 5, tzinfo=KST)
    pre = JobRun(job_name="pre_brief", slot_key="2026-11-24", status="succeeded", attempts=1,
                 summary={"etf_probe": {"result": "network_error", "date": "2026-11-23"}})
    db.add(pre)
    db.commit()
    out = jobs._job_official_retry(db, date(2026, 11, 24), now)
    assert out["etf_probe"]["result"] == "ok" and len(probes) == 1
    for summary in ({"etf_probe": {"result": "auth_failed"}},  # 결론 난 결과는 다시 안 함
                    {"etf_probe": {"result": "skipped", "reason": "KRX_API_KEY 없음"}},
                    {}):
        pre.summary = summary
        db.commit()
        out = jobs._job_official_retry(db, date(2026, 11, 24), now)
        assert "etf_probe" not in out
    pre.summary = {"etf_probe": {"result": "skipped", "reason": "KRX 연결 실패(직전 호출 시간 초과) — 다음 개장 전에 다시 확인"}}
    db.commit()
    out = jobs._job_official_retry(db, date(2026, 11, 24), now)
    assert "etf_probe" in out and len(probes) == 2


def test_static_paper_page_has_github_register_without_form(calendar_2026, tmp_path, monkeypatch):
    """공개 사이트에도 새 실험 등록 칸이 있다. 폼·토큰 없이 GitHub '새 파일' 화면(inbox/)으로만 연결한다."""
    from app.site import build_site
    monkeypatch.delenv("SL_SITE_REPO", raising=False)
    monkeypatch.setenv("GITHUB_REPOSITORY", "kmdjjxn07/signal-ledger")
    out = tmp_path / "site"
    build_site(out)
    html = (out / "paper" / "index.html").read_text(encoding="utf-8")
    assert "새 실험 등록" in html and "data-gh-register" in html
    assert 'data-repo="kmdjjxn07/signal-ledger"' in html
    assert 'name="initial_capital"' in html and 'name="duration_trading_days"' in html
    assert "<form" not in html and "csrf_token" not in html
    js = (out / "static" / "app.js").read_text(encoding="utf-8")
    assert "experiment.register" in js and "/new/" in js


def test_site_repo_ignores_odd_values(monkeypatch):
    from app.config import get_settings
    monkeypatch.setenv("SL_SITE_REPO", 'x"><script>')
    assert get_settings().safe_site_repo == "kmdjjxn07/signal-ledger"
    monkeypatch.setenv("SL_SITE_REPO", "someone/fork-repo")
    assert get_settings().safe_site_repo == "someone/fork-repo"

