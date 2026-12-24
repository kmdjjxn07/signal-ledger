"""
GitHub Actions(무료, 공개 저장소)에서 서버 없이 시그널 원장을 돌리는 실행기.

    python -m app.ci run                 상태 복원 → 제출 파일 반영 → 예약 작업 → 상태 저장 → 공개 사이트 생성
    python -m app.ci build-site          상태 파일로 공개 사이트(_site/)만 다시 만들기 (내 컴퓨터에서 미리보기)
    python -m app.ci local-refresh       (내 컴퓨터) GitHub에서 받은 상태로 내 DB를 새로 만들기. 계정·보유종목은 보존
    python -m app.ci init-from-local     (내 컴퓨터, 처음 한 번) 지금까지 입력한 기록으로 공개 상태 파일 만들기
    python -m app.ci gen-key             공급자 자료 암호화 열쇠(SL_STATE_KEY) 새로 만들기

한 번의 실행은 '전부 저장되거나 전부 저장되지 않는다': 중간에 예기치 못한 오류로 멈추면 상태 파일을 쓰지 않으므로
GitHub에 아무것도 커밋되지 않고, 제출 파일은 다음 실행 때 다시 처리된다.
비밀값(API 키)은 GitHub Secrets → 환경변수로만 받으며 출력하지 않는다.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
from datetime import datetime, timedelta
from pathlib import Path

from app.config import ROOT
from app.timeutil import KST

STATE_DIR = Path(os.environ.get("SL_STATE_DIR") or (ROOT / "state"))
# AI 조사 후보 목록은 state/에 둔다(워크플로가 이미 state/를 커밋하므로 설정 변경 불필요. 복원 대상은 아님)
RESEARCH_DIR = Path(os.environ.get("SL_RESEARCH_DIR") or STATE_DIR)
CANDIDATE_COUNT = 30
SITE_DIR = Path(os.environ.get("SL_SITE_DIR") or (ROOT / "_site"))
CI_ACTOR = "owner:inbox"


def _ci_db_path() -> Path:
    return Path(os.environ.get("SL_CI_DB") or (ROOT / "data" / "ci-ledger.db"))


def _sqlite_url(p: Path) -> str:
    return f"sqlite:///{p.resolve().as_posix()}"


def migrate(url: str) -> None:
    from alembic import command
    from alembic.config import Config
    cfg = Config(str(ROOT / "alembic.ini"))
    cfg.set_main_option("script_location", str(ROOT / "migrations"))
    cfg.set_main_option("sqlalchemy.url", url)
    command.upgrade(cfg, "head")


def use_db(path: Path) -> str:
    from app import db as dbmod
    url = _sqlite_url(path)
    os.environ["SL_DATABASE_URL"] = url
    dbmod.configure(url)
    return url


def prepare_db(path: Path, state_dir: Path = STATE_DIR) -> dict:
    from app.state import has_state, restore
    from app.config import get_settings
    loaded = restore(state_dir, path, get_settings().state_key or None) if has_state(state_dir) else 0
    if not loaded:
        path.parent.mkdir(parents=True, exist_ok=True)
        if path.exists():
            path.unlink()
    url = use_db(path)
    migrate(url)
    from app import db as dbmod
    dbmod.configure(url)  # 마이그레이션 뒤 새 연결
    return {"restored_files": loaded}


def _secret_values() -> list[str]:
    from app.config import get_settings
    s = get_settings()
    return [v for v in (s.krx_api_key, s.dart_api_key, s.gemini_api_key, s.fred_api_key, s.state_key,
                         s.kis_app_key, s.kis_app_secret, s.kakao_rest_api_key, s.kakao_client_secret,
                         s.kakao_refresh_token) if v]


def _state_key() -> str | None:
    from app.config import get_settings
    return get_settings().state_key or None


# ---------------------------------------------------------------- 제출 파일

def process_inbox(inbox: Path | None = None) -> list[dict]:
    from app.commands import AI_ACTOR, CommandError, apply_command, inbox_author, inbox_dir, parse_inbox_file, pending_files
    from app.db import session_factory
    inbox = inbox or inbox_dir()
    done_dir = inbox / "processed"
    results = []
    for path in pending_files(inbox):
        result = {"file": path.name, "processed_at": datetime.now(KST).isoformat(timespec="seconds"),
                  "ok": False, "messages": [], "error": None}
        db = session_factory()()
        try:
            raw = path.read_bytes()
            cmds = parse_inbox_file(raw)
            actor = AI_ACTOR if inbox_author(raw) == "claude" else CI_ACTOR
            result["author"] = "AI(Claude)" if actor == AI_ACTOR else "소유자"
            for i, c in enumerate(cmds, 1):
                msg, _ = apply_command(db, c["kind"], c.get("payload") or {}, actor)
                result["messages"].append(f"{i}. {c['kind']}: {msg}")
            db.commit()
            result["ok"] = True
        except CommandError as e:
            db.rollback()
            result["error"] = f"거부(아무것도 반영하지 않음): {e}"
        except Exception as e:  # noqa: BLE001 - 규칙 위반(LedgerViolation 등)도 파일 단위로 거부
            db.rollback()
            result["error"] = f"거부(아무것도 반영하지 않음): {type(e).__name__}: {e}"
        finally:
            db.close()
        done_dir.mkdir(parents=True, exist_ok=True)
        target = done_dir / path.name
        if target.exists():
            target = done_dir / f"{path.stem}-{datetime.now(KST).strftime('%H%M%S')}.json"
        shutil.move(str(path), str(target))
        (done_dir / f"{target.stem}.result.json").write_text(json.dumps(result, ensure_ascii=False, indent=2),
                                                            encoding="utf-8", newline="\n")
        results.append(result)
    return results


# ---------------------------------------------------------------- AI 조사 후보 목록

def build_candidates(top_n: int = CANDIDATE_COUNT) -> dict:
    """AI(Claude 예약 작업)가 읽는 공개 후보 목록. KRX 숫자는 넣지 않고 순서·코드·이름·조사 상태만 담는다.
    규칙: 직전 공식 거래일 KRX 거래대금 상위(ETF·지수·위험 표시 종목 제외)."""
    from sqlalchemy import func, select

    from app.db import session_scope
    from app.models import Hypothesis, Instrument, OfficialPrice, ResearchVersion
    from app.timeutil import to_kst
    with session_scope() as db:
        as_of = db.scalar(select(func.max(OfficialPrice.trading_date)).where(~OfficialPrice.code.like("IDX:%")))
        out: dict = {"rule": f"직전 공식 거래일 KRX 거래대금 상위 {top_n}종목(ETF·지수·관리종목 등 위험 표시 제외)",
                     "data_source": "KRX 통계정보(한국거래소 OPEN API) — 순위만 공개하고 수치는 공개하지 않음",
                     "as_of": as_of.isoformat() if as_of else None, "candidates": []}
        if as_of is None:
            return out
        rows = db.execute(
            select(Instrument.code, Instrument.name, Instrument.market)
            .join(OfficialPrice, OfficialPrice.code == Instrument.code)
            .where(OfficialPrice.trading_date == as_of, OfficialPrice.trading_value.is_not(None),
                   Instrument.is_etf == False, Instrument.managed_issue == False,  # noqa: E712
                   ~Instrument.code.like("IDX:%"))
            .order_by(OfficialPrice.trading_value.desc(), Instrument.code).limit(top_n * 2)).all()
        seen = set()
        for code, name, market in rows:
            if code in seen:
                continue
            seen.add(code)
            rv = db.scalar(select(ResearchVersion).where(ResearchVersion.code == code)
                           .order_by(ResearchVersion.id.desc()).limit(1))
            hyp = db.scalar(select(Hypothesis).where(Hypothesis.code == code, Hypothesis.status == "활성").limit(1))
            out["candidates"].append({
                "rank": len(out["candidates"]) + 1, "code": code, "name": name, "market": market,
                "last_research": None if rv is None else {
                    "date": to_kst(rv.checked_at).date().isoformat(), "status": rv.status,
                    "by": "AI(Claude)" if rv.created_by.startswith("ai:") else "소유자",
                    "failed_reasons": rv.failed_reasons[:5], "next_checks": rv.next_checks[:5]},
                "active_hypothesis": hyp.uid if hyp else None})
            if len(out["candidates"]) >= top_n:
                break
    return out


FULL_SNAPSHOT_MIN = 500  # 이만큼 종목 가격이 있어야 '그날 전체 시장 자료'로 본다


def _full_snapshot_date():  # noqa: ANN202
    """전체 시장 일별 자료가 DB에 있는 가장 최근 날짜. 공개 상태에는 기록 종목 가격만 남기므로,
    KRX 자료를 새로 받은 실행에서만 값이 나온다."""
    from sqlalchemy import func, select

    from app.db import session_scope
    from app.models import OfficialPrice
    with session_scope() as db:
        rows = db.execute(select(OfficialPrice.trading_date, func.count()).where(~OfficialPrice.code.like("IDX:%"))
                          .group_by(OfficialPrice.trading_date).order_by(OfficialPrice.trading_date.desc())
                          .limit(5)).all()
    return next((d for d, n in rows if n >= FULL_SNAPSHOT_MIN), None)


def write_candidates(research_dir: Path = RESEARCH_DIR, min_rows: int | None = None) -> bool:
    """전체 시장 자료가 있을 때만 후보 목록을 새로 쓴다. 없으면 기존 목록을 그대로 둔다(빈 목록으로 덮어쓰지 않음)."""
    global FULL_SNAPSHOT_MIN
    if min_rows is not None:
        FULL_SNAPSHOT_MIN = min_rows
    path = research_dir / "candidates.json"
    snap = _full_snapshot_date()
    if snap is None:
        return False
    data = build_candidates()
    if data["as_of"] != snap.isoformat():
        return False
    if path.exists():
        try:
            old_as_of = json.loads(path.read_text(encoding="utf-8")).get("as_of")
        except (OSError, ValueError):
            old_as_of = None
        if old_as_of and old_as_of > data["as_of"]:
            return False
    text = json.dumps(data, ensure_ascii=False, indent=1) + "\n"
    if path.exists() and path.read_text(encoding="utf-8") == text:
        return False
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")
    return True


def build_watchlist() -> dict:
    """AI 장중 뉴스 점검이 읽는 감시 목록: 활성 가설·현재 후보·모의 실험 보유 종목(코드·이름만, 수치 없음).
    개인 보유종목(holdings)은 넣지 않는다."""
    from sqlalchemy import select

    from app.db import session_scope
    from app.models import Alert, Experiment, Instrument
    from app.paper.ledger import replay
    from app.services.briefings import watch_codes
    with session_scope() as db:
        reasons: dict[str, set] = {}
        for c in watch_codes(db):
            reasons.setdefault(c, set()).add("가설·후보")
        for exp in db.scalars(select(Experiment).where(Experiment.status.in_(["첫판단대기", "운용중"]))):
            for p in replay(db, exp).held:
                reasons.setdefault(p.code, set()).add("모의 보유")
        items = []
        for code in sorted(reasons):
            inst = db.get(Instrument, code)
            last = db.scalar(select(Alert).where(Alert.code == code).order_by(Alert.id.desc()).limit(1))
            items.append({"code": code, "name": inst.name if inst else None, "why": sorted(reasons[code]),
                          "last_alert": None if last is None else {"severity": last.severity, "title": last.title,
                                                                   "url": last.url}})
    return {"rule": "활성 가설·현재 후보·모의 실험 보유 종목. 수치는 넣지 않음.", "codes": items}


def write_watchlist(research_dir: Path = RESEARCH_DIR) -> bool:
    path = research_dir / "watchlist.json"
    text = json.dumps(build_watchlist(), ensure_ascii=False, indent=1) + "\n"
    if path.exists() and path.read_text(encoding="utf-8") == text:
        return False
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")
    return True


def write_paper_portfolio(research_dir: Path = RESEARCH_DIR) -> bool:
    """Claude 모의운용 예약 작업이 읽는 요약(state/paper_claude.json)."""
    from app.db import session_scope
    from app.paper.claude_trader import portfolio_snapshot
    with session_scope() as db:
        data = portfolio_snapshot(db)
    path = research_dir / "paper_claude.json"
    text = json.dumps(data, ensure_ascii=False, indent=1) + "\n"
    if path.exists() and path.read_text(encoding="utf-8") == text:
        return False
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")
    return True


# ---------------------------------------------------------------- 주간 성적표

WEEKLY_DIR_NAME = Path("reports") / "weekly"


def weekly_report(now: datetime) -> dict:
    """지난주 주간 성적표를 만들 수 있으면 만든다(한 주에 한 번, 만든 뒤 고치지 않음)."""
    from app.db import session_scope
    from app.services.weekly_report import maybe_generate
    with session_scope() as db:
        return maybe_generate(db, now)


def write_weekly_files(state_dir: Path | None = None) -> list[str]:
    """DB의 주간 성적표 중 아직 파일이 없는 것을 state/reports/weekly/<주>.md로 쓴다."""
    from app.db import session_scope
    from app.services.weekly_report import write_markdown
    with session_scope() as db:
        return write_markdown(db, (state_dir or STATE_DIR) / WEEKLY_DIR_NAME)


# ---------------------------------------------------------------- 데이터 보조 작업

def ensure_watch_prices(now: datetime) -> dict:
    """관찰 종목(가설·심층검증)의 직전 거래일 공식 가격이 없으면 그날 KRX 공식 일별 자료를 다시 받는다.
    (공개 상태에는 관찰 종목 가격만 남기므로, 새로 관찰을 시작한 종목은 이렇게 채운다)"""
    from app.config import get_settings
    from app.db import session_scope
    from app.services.briefings import watch_codes
    from app.services.calendar import CalendarUnknown, previous_trading_day
    from app.services.market_data import latest_official, sync_official_daily
    if not get_settings().krx_api_key:
        return {"result": "skipped", "reason": "KRX_API_KEY 없음"}
    with session_scope() as db:
        try:
            prev = previous_trading_day(db, now.date())
        except CalendarUnknown as e:
            return {"result": "skipped", "reason": f"캘린더 미확인: {e}"}
        if prev is None:
            return {"result": "skipped", "reason": "직전 거래일 미확인"}
        missing = [c for c in watch_codes(db) if latest_official(db, c, prev) is None]
        if not missing:
            return {"result": "ok", "missing": 0}
        summary = sync_official_daily(db, prev)
        return {"result": "synced", "date": prev.isoformat(), "missing": len(missing), "results": summary["results"]}


def weekly_dart_sync(now: datetime) -> dict:
    from sqlalchemy import func, select

    from app.config import get_settings
    from app.db import session_scope
    from app.models import FetchLog
    from app.services.market_data import sync_dart_corp_codes
    from app.timeutil import utcnow
    if not get_settings().dart_api_key:
        return {"result": "skipped", "reason": "DART_API_KEY 없음"}
    from app.jobs import ai_candidate_codes
    from app.services.briefings import watch_codes
    with session_scope() as db:
        last = db.scalar(select(func.max(FetchLog.requested_at)).where(FetchLog.provider == "dart",
                                                                       FetchLog.operation == "corp_codes"))
        codes = set(watch_codes(db)) | set(ai_candidate_codes(15))
        reason, missing = dart_sync_due(db, last, utcnow(), codes)
        if reason is None:
            return {"result": "skipped", "reason": "최근 7일 안에 시도함"}
        n, err = sync_dart_corp_codes(db, "job:dart_corp_codes")
        return {"result": "failed" if err else "ok", "updated": n, "error": err, "why": reason, "missing": missing}


def dart_sync_due(db, last, now_utc: datetime, codes: set[str]) -> tuple[str | None, list[str]]:  # noqa: ANN001
    """DART 고유번호 목록을 다시 받을 이유. (이유 또는 None, 고유번호 없는 감시 종목).
    평소엔 7일마다. 감시·AI 후보 종목(ETF 제외) 중 고유번호가 없는 게 있으면 하루 한 번까지 앞당긴다
    (신규 상장·새 후보가 다음 주까지 공시 감시에서 빠지지 않게)."""
    from sqlalchemy import select

    from app.models import Instrument
    missing = sorted(i.code for i in db.scalars(select(Instrument).where(Instrument.code.in_(codes)))
                     if not i.is_etf and not i.corp_code) if codes else []
    if last is None or last <= now_utc - timedelta(days=7):
        return "주간 갱신", missing
    if missing and last <= now_utc - timedelta(days=1):
        return "고유번호 없는 감시 종목", missing
    return None, missing


NOTIFY_FILE = ROOT / "_notify.md"


def write_notification(inbox_results: list[dict], now: datetime) -> int:
    """새 알림이 있으면 _notify.md를 쓴다(워크플로가 저장소 이슈로 올림). 알림 수를 돌려준다."""
    from app.db import session_scope
    from app.notify import collect, render
    try:
        with session_scope() as db:
            lines = collect(db, inbox_results, now)
    except Exception as e:  # noqa: BLE001 - 알림 실패가 원장 실행을 막지 않게
        print(f"[알림] 만들지 못함: {type(e).__name__}")
        return 0
    from app.providers import kakao
    if kakao.configured():
        _kakao_first_check(now)
    if not lines:
        return 0
    if kakao.configured():
        from app.notify import site_url
        try:
            out = kakao.send(kakao.pack(lines, f"[시그널 원장] {now.astimezone(KST).strftime('%m/%d %H:%M')}"),
                             site_url() or "https://github.com", STATE_DIR, _state_key())
            print(f"[알림] 카카오톡 {out['sent']}건 보냄" + (" (리프레시 토큰 갱신·암호화 저장)" if out["token_rotated"] else ""))
        except kakao.KakaoError as e:
            lines.append(f"- 📵 카카오톡 알림 전송 실패: {e} — 토큰이 만료됐으면 guide/KAKAO_알림.md의 '다시 연결'을 하세요.")
            print(f"[알림] 카카오톡 전송 실패: {e}")
    NOTIFY_FILE.write_text(render(lines, now), encoding="utf-8", newline="\n")
    return len(lines)


def _kakao_first_check(now: datetime) -> None:
    """Secret의 리프레시 토큰이 새로 들어오면(처음 연결·다시 연결) 실행기에서 연결 확인 메시지를 한 번 보낸다."""
    from app.db import session_scope
    from app.notify import site_url
    from app.providers import kakao
    from app.services.settings_store import get_setting, put_setting
    seed = kakao._seed(get_settings_cached().kakao_refresh_token)
    with session_scope() as db:
        if get_setting(db, "kakao_status").get("confirmed_seed") == seed:
            return
    try:
        kakao.send([f"[시그널 원장] {now.astimezone(KST).strftime('%m/%d %H:%M')} GitHub 실행기에서 카카오톡 알림이 연결됐어요. "
                    "앞으로 경고·체결·판정 같은 새 일이 생길 때만 보내요."],
                   site_url() or "https://github.com", STATE_DIR, _state_key())
    except kakao.KakaoError as e:
        print(f"[알림] 카카오톡 연결 확인 실패: {e}")
        return
    with session_scope() as db:
        put_setting(db, "kakao_status", {"confirmed_seed": seed, "confirmed_at": now.isoformat(timespec="minutes")})


def get_settings_cached():  # noqa: ANN201
    from app.config import get_settings
    return get_settings()


def daily_financials(now: datetime) -> dict:
    """감시 목록·AI 후보 상위 15종목의 DART 주요계정을 state/financials/에 둔다(7일마다 갱신, 실행당 최대 6종목)."""
    from app.db import session_scope
    from app.services.financials import write_financials
    codes = [c["code"] for c in build_watchlist()["codes"]]
    try:
        cand = json.loads((RESEARCH_DIR / "candidates.json").read_text(encoding="utf-8")).get("candidates", [])
    except (OSError, ValueError):
        cand = []
    for c in cand[:15]:
        if c.get("code") not in codes:
            codes.append(c["code"])
    if not codes:
        codes = ["005930"]  # 후보가 아직 없을 때 소유자 요청 종목
    with session_scope() as db:
        return write_financials(db, codes, RESEARCH_DIR / "financials", now.date())


def tick(now: datetime) -> list[str]:
    from app.db import session_scope
    from app.jobs import due_slots, run_job
    with session_scope() as db:
        slots = due_slots(db, now)
    ran = []
    for name, slot in slots:
        run = run_job(name, slot, now.date(), now)
        if run is not None:
            ran.append(f"{name}@{slot}={run.status}")
    return ran


# ---------------------------------------------------------------- 명령

def cmd_run(args: argparse.Namespace) -> int:
    from app.config import get_settings
    s = get_settings()
    if (s.krx_api_key or s.naver_quote_enabled or s.kis_app_key) and not s.state_key:
        print("[중단] KRX 키(또는 네이버 시세)가 설정됐는데 SL_STATE_KEY가 없습니다. 공급자 자료를 평문으로 공개 저장소에 "
              "저장하지 않으려고 실행하지 않았습니다. 'python -m app.ci gen-key'로 열쇠를 만들어 GitHub Secrets에 "
              "SL_STATE_KEY로 넣으세요.")
        return 1
    if s.state_key:
        from app.state import _fernet
        _fernet(s.state_key)  # 형식이 틀리면 여기서 바로 알림
    now = datetime.fromisoformat(args.now).astimezone(KST) if args.now else datetime.now(KST)
    db_path = _ci_db_path()
    report: dict = {"now_kst": now.isoformat(timespec="minutes"), **prepare_db(db_path)}
    inbox_results = process_inbox()
    report["inbox"] = [{"file": r["file"], "ok": r["ok"]} for r in inbox_results]
    if not args.skip_jobs:
        for name, fn in (("watch_prices", ensure_watch_prices), ("dart_corp_codes", weekly_dart_sync),
                         ("financials", daily_financials)):
            try:
                report[name] = fn(now)
            except Exception as e:  # noqa: BLE001 - 보조 작업 실패는 기록만 하고 계속
                report[name] = {"result": "failed", "error": f"{type(e).__name__}"}
        report["jobs"] = tick(now)
        try:
            report["weekly_report"] = weekly_report(now)
        except Exception as e:  # noqa: BLE001 - 성적표 실패가 원장 실행을 막지 않게
            report["weekly_report"] = {"result": "failed", "error": f"{type(e).__name__}"}
    report["weekly_report_files"] = write_weekly_files()
    report["candidates_changed"] = write_candidates()
    report["watchlist_changed"] = write_watchlist()
    report["paper_portfolio_changed"] = write_paper_portfolio()
    report["notify"] = write_notification(inbox_results, now)
    from app.state import write_state
    report["state"] = write_state(db_path, STATE_DIR, _secret_values(), _state_key())
    from app.site import build_site
    report["site"] = build_site(SITE_DIR)
    print(json.dumps(report, ensure_ascii=False, indent=2, default=str))
    return 0


def cmd_build_site(args: argparse.Namespace) -> int:  # noqa: ARG001
    prepare_db(_ci_db_path())
    from app.site import build_site
    print(json.dumps(build_site(SITE_DIR), ensure_ascii=False, indent=2))
    return 0


def cmd_local_refresh(args: argparse.Namespace) -> int:
    """GitHub에서 Pull 받은 state/로 내 컴퓨터 DB를 새로 만든다. 로그인 계정·보유종목은 기존 DB에서 옮겨 온다."""
    from app.config import get_settings
    from app.state import LOCAL_ONLY_TABLES, copy_rows, has_state
    url = get_settings().database_url
    if not url.startswith("sqlite:///"):
        print("local-refresh는 SQLite DB에서만 동작합니다.")
        return 2
    if not has_state(STATE_DIR):
        print("state/ledger.sql이 없습니다. GitHub Desktop에서 Pull(가져오기)을 먼저 하세요.")
        return 2
    local = Path(url.split("///", 1)[1])
    tmp = local.with_name(local.stem + ".refresh.db")
    prepare_db(tmp)
    kept = {}
    if local.exists():
        backup_dir = get_settings().backup_dir
        backup_dir.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now(KST).strftime("%Y%m%d-%H%M%S")
        shutil.copy2(local, backup_dir / f"before-refresh-{stamp}.db")
        kept = copy_rows(local, tmp, LOCAL_ONLY_TABLES)
    from app import db as dbmod
    dbmod.engine().dispose()
    if local.exists():
        # 파일을 지우고 바꾸는 대신 SQLite 백업 기능으로 내용을 통째로 덮어쓴다.
        # Windows에서 웹 화면(run_web)이 DB를 열어 둔 상태여도 동작한다.
        import sqlite3
        src = sqlite3.connect(str(tmp))
        dst = sqlite3.connect(str(local), timeout=60)
        try:
            src.backup(dst)
        except sqlite3.OperationalError as e:
            print(f"[중단] 내 DB를 갱신하지 못했습니다({e}). 웹 화면 등에서 저장 중일 수 있으니 잠시 뒤 다시 실행하세요. "
                  "내 DB는 바뀌지 않았습니다.")
            return 1
        finally:
            src.close()
            dst.close()
        try:
            tmp.unlink()
        except OSError:
            pass  # 임시 파일은 다음 갱신 때 덮어쓴다(data/ 폴더라 GitHub에 올라가지 않음)
    else:
        shutil.move(str(tmp), str(local))
    use_db(local)
    msg = {"result": "ok", "db": local.name, "kept_local_rows": kept}
    if args.prices:
        msg["holding_prices"] = refresh_holding_prices()
    print(json.dumps(msg, ensure_ascii=False, indent=2))
    print("완료: 공개 원장의 최신 상태를 내 DB에 반영했습니다. 웹 화면을 새로고침하세요.")
    return 0


def cmd_init_from_local(args: argparse.Namespace) -> int:  # noqa: ARG001
    """(처음 한 번) 내 컴퓨터 DB에 이미 입력한 기록을 공개 상태 파일의 출발점으로 만든다.
    로그인 계정·보유종목·원본 응답은 넣지 않는다. 이미 state/가 있으면 덮어쓰지 않는다."""
    from app.config import get_settings
    from app.state import has_state, write_state
    url = get_settings().database_url
    if not url.startswith("sqlite:///"):
        print("SQLite DB에서만 동작합니다.")
        return 2
    if has_state(STATE_DIR):
        print("state/ledger.sql이 이미 있습니다. 공개 원장을 덮어쓰지 않습니다.")
        return 2
    local = Path(url.split("///", 1)[1])
    if not local.exists():
        print("내 DB가 없습니다.")
        return 2
    migrate(url)
    rep = write_state(local, STATE_DIR, _secret_values(), _state_key())
    print(json.dumps(rep, ensure_ascii=False, indent=2))
    print("완료: state/ 폴더가 생겼습니다. 보유종목·계정은 들어가지 않았습니다. GitHub Desktop에서 커밋·푸시하세요.")
    return 0


def refresh_holding_prices() -> dict:
    """보유종목 평가용 KRX 공식 가격(최근 2거래일)을 내 컴퓨터 DB에만 받는다. 공개 저장소에는 올라가지 않는다."""
    from sqlalchemy import select

    from app.config import get_settings
    from app.db import session_scope
    from app.models import Holding
    from app.services.calendar import CalendarUnknown, previous_trading_day
    from app.services.market_data import sync_official_daily
    from app.timeutil import today_kst
    if not get_settings().krx_api_key:
        return {"result": "skipped", "reason": "내 컴퓨터 .env에 KRX_API_KEY 없음"}
    out = {}
    with session_scope() as db:
        if not db.scalars(select(Holding)).first():
            return {"result": "skipped", "reason": "보유종목 없음"}
        d = today_kst()
        try:
            days = []
            p = previous_trading_day(db, d)
            while p is not None and len(days) < 2:
                days.append(p)
                p = previous_trading_day(db, p)
        except CalendarUnknown as e:
            return {"result": "skipped", "reason": f"캘린더 미확인: {e}"}
        for day in days:
            out[day.isoformat()] = sync_official_daily(db, day)["results"]
    return out


def cmd_gen_key(args: argparse.Namespace) -> int:  # noqa: ARG001
    from app.state import generate_key
    print("아래 한 줄이 새 SL_STATE_KEY입니다. GitHub Secrets(SL_STATE_KEY)와 내 .env 두 곳에만 넣고, 다른 곳에 적지 마세요.")
    print("이 열쇠를 잃어버리면 암호화된 가격 기록을 다시 읽을 수 없습니다(별도로 안전하게 보관 권장).")
    print()
    print(generate_key())
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="python -m app.ci")
    sub = p.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("--now", help="시험용: 이 시각(ISO, 시간대 포함)으로 실행")
    r.add_argument("--skip-jobs", action="store_true", help="제출 파일 반영과 사이트 생성만")
    sub.add_parser("build-site")
    lr = sub.add_parser("local-refresh")
    lr.add_argument("--prices", action="store_true", help="보유종목 평가용 KRX 가격도 받기(내 .env의 키 사용)")
    sub.add_parser("init-from-local")
    sub.add_parser("gen-key")
    args = p.parse_args(argv)
    from app.state import StateKeyError
    try:
        return {"run": cmd_run, "build-site": cmd_build_site, "local-refresh": cmd_local_refresh,
                "init-from-local": cmd_init_from_local, "gen-key": cmd_gen_key}[args.cmd](args)
    except StateKeyError as e:
        print(f"[중단] {e}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
