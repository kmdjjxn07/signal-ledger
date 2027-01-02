"""
예약 작업 정의와 실행 규칙.

각 작업: 실행 잠금(job_locks, 만료시간 있음) · 멱등성 키(job_name + slot_key 유일) · 중복 실행 방지 ·
재시도(실패 시 같은 슬롯에서 최대 N회) · 시간 제한(외부 호출 타임아웃 + 초과 기록) · 실패 로그 ·
실제 시작·완료 시각 · 작업별 쓰기 권한(scope).

'예약이 등록됨'과 '실제 성공'은 job_runs.status로 구분된다.
"""
from __future__ import annotations

import os
import socket
import traceback
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db import session_scope
from app.models import Experiment, JobLock, JobRun
from app.services.calendar import day_info, is_in_regular_session
from app.services.settings_store import get_setting
from app.timeutil import KST, now_kst, to_kst, utcnow

HOLDER = f"{socket.gethostname()}:{os.getpid()}"


@dataclass(frozen=True)
class JobSpec:
    name: str
    label: str
    scopes: frozenset[str]
    timeout_sec: int
    max_attempts: int
    run: Callable[[Session, date, datetime], dict]


# ---------------------------------------------------------------- 잠금

def acquire_lock(db: Session, name: str, ttl_sec: int, holder: str = HOLDER) -> bool:
    now = utcnow()
    lock = db.get(JobLock, name)
    if lock is None:
        db.add(JobLock(name=name, holder=holder, acquired_at=now, expires_at=now + timedelta(seconds=ttl_sec)))
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            return False
        return True
    if lock.expires_at < now or lock.holder == holder:
        lock.holder, lock.acquired_at, lock.expires_at = holder, now, now + timedelta(seconds=ttl_sec)
        db.commit()
        return True
    return False


def release_lock(db: Session, name: str, holder: str = HOLDER) -> None:
    lock = db.get(JobLock, name)
    if lock is not None and lock.holder == holder:
        db.delete(lock)
        db.commit()


# ---------------------------------------------------------------- 작업 본문

def _job_pre_brief(db: Session, day: date, now: datetime) -> dict:
    """개장 전 브리핑. 직전 거래일 KRX 공식 자료가 아직 없으면(마감 작업 때 미발표였던 경우) 먼저 다시 받는다."""
    from app.services.briefings import run_pre_brief
    out = {"catch_up": catch_up_previous_official(db, day)}
    db.commit()
    if _catch_up_network_down(out["catch_up"]):
        out["etf_probe"] = {"result": "skipped", "reason": "KRX 연결 실패(직전 호출 시간 초과) — 다음 개장 전에 다시 확인"}
    else:
        out["etf_probe"] = probe_etf_daily(db, day)
        db.commit()
    out["close_fills"] = fill_pending_close_orders(db, now)
    db.commit()
    out["overdue_settlement"] = settle_overdue(db, day)
    from app.services.briefings import late_close_brief
    from app.services.evaluation import evaluate_due
    out["late_close_brief"] = late_close_brief(db, day)  # 어제 마감 브리핑(어제 오후엔 KRX 자료가 없어 보류됐던 것)
    out["evaluation"] = evaluate_due(db, day - timedelta(days=1))  # 어제가 판정일인 가설도 오늘 아침 판정
    db.commit()
    out.update(run_pre_brief(db, day) or {})
    return out


def fill_pending_close_orders(db: Session, now: datetime) -> dict:
    """종가 체결 주문(daily 모드)을 KRX 공식 종가가 들어온 만큼 체결한다."""
    from app.paper.execution import fill_close_orders
    from app.services.settings_store import get_setting as _gs
    cfg = {**_gs(db, "paper_defaults"), "min_trading_value_krw": 1_000_000_000}
    out = {}
    # 엔진 실험이든 Claude 직접 운용 실험이든, 체결 기록은 그 실험의 실행 주체 이름으로 남는다(가격은 KRX 공식 종가만).
    for exp in db.scalars(select(Experiment).where(Experiment.status.in_(["운용중"]))):
        lock_name = f"experiment:{exp.id}"
        if not acquire_lock(db, lock_name, ttl_sec=600):
            out[str(exp.id)] = "잠금 중"
            continue
        try:
            out[str(exp.id)] = fill_close_orders(db, exp, now, cfg, actor=exp.execution_owner)
            db.commit()
        finally:
            release_lock(db, lock_name)
    return out


def _job_dart_watch(db: Session, day: date, now: datetime) -> dict:
    """감시 종목(가설·후보·모의 보유 + AI 조사 후보 상위 15)의 DART 공시를 확인해 위험·주의 공시를 경고로 남긴다.
    AI 후보까지 보는 이유: 가설이 생기기 전 5일 안의 경고도 신규 매수 차단에 쓰이므로 미리 쌓아 둔다."""
    from app.paper.ledger import replay
    from app.services.alerts import dart_watch
    from app.services.briefings import watch_codes
    codes = set(watch_codes(db))
    for exp in db.scalars(select(Experiment).where(Experiment.status.in_(["첫판단대기", "운용중"]))):
        codes |= {p.code for p in replay(db, exp).held}
    codes |= set(ai_candidate_codes(15))
    return dart_watch(db, sorted(codes), day)


def ai_candidate_codes(limit: int) -> list[str]:
    """state/candidates.json(공개 상태의 AI 조사 후보) 상위 종목 코드. 없으면 빈 목록."""
    import json

    from app.config import ROOT
    try:
        data = json.loads((ROOT / "state" / "candidates.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    return [c["code"] for c in data.get("candidates", [])[:limit] if c.get("code")]


def catch_up_previous_official(db: Session, day: date, lookback: int = 5) -> dict:
    """직전 거래일부터 최대 lookback 거래일을 거슬러 올라가며, KRX 공식 자료가 비어 있는 날을 다시 받는다.
    (KRX 일별 자료는 다음 영업일 아침에야 올라오고, GitHub 실행이 빠지는 날도 있어 빈 날이 생길 수 있다)"""
    from app.config import get_settings
    from app.services.calendar import CalendarUnknown, previous_trading_day
    from app.services.market_data import is_full_day, latest_official, sync_official_daily
    if not get_settings().krx_api_key:
        return {"result": "skipped", "reason": "KRX_API_KEY 없음"}
    synced, present, d = [], [], day
    for _ in range(lookback):
        try:
            d = previous_trading_day(db, d)
        except CalendarUnknown as e:
            if synced or present:
                break
            return {"result": "skipped", "reason": f"캘린더 미확인: {e}"}
        if d is None:
            break
        if latest_official(db, "IDX:KOSPI", d) is not None and is_full_day(db, d):
            present.append(d.isoformat())
            break  # 이 날 지수·전체 종목 자료가 있으면 그 이전은 이미 채워진 것으로 본다
        summary = sync_official_daily(db, d)
        synced.append({"date": d.isoformat(), "results": summary["results"]})
        if _krx_network_down(summary["results"]):
            break  # KRX 연결이 안 되면 더 이전 날짜는 다음 실행에서 다시 시도
    if not synced:
        return {"result": "ok", "detail": "빈 날 없음", "checked_until": present[-1] if present else None}
    return {"result": "synced", "days": synced}


def _krx_network_down(results: dict) -> bool:
    return any(v in ("network_error", "skipped_network") for v in results.values())


def _catch_up_network_down(catch_up: dict) -> bool:
    return any(_krx_network_down(x.get("results", {})) for x in catch_up.get("days", []))


def previous_official_missing(db: Session, day: date) -> bool:
    """직전 거래일의 KRX 공식 지수(코스피) 또는 전체 종목 자료가 아직 없으면 True. 캘린더 미확인이면 False(추측하지 않음)."""
    from app.services.calendar import CalendarUnknown, previous_trading_day
    from app.services.market_data import is_full_day, latest_official
    try:
        d = previous_trading_day(db, day)
    except CalendarUnknown:
        return False
    if d is None:
        return False
    return latest_official(db, "IDX:KOSPI", d) is None or not is_full_day(db, d)


def _job_official_retry(db: Session, day: date, now: datetime) -> dict:
    """개장 전 작업에서 KRX 연결 실패 등으로 직전 거래일 공식 자료를 못 받았을 때, 장중에 한 시간마다 다시 받는다.
    받으면 그날 마감 브리핑(보류분)·가설 판정·종가 체결 대기 주문을 이어서 처리한다(마감 작업까지 기다리지 않음)."""
    from app.services.briefings import late_close_brief
    from app.services.evaluation import evaluate_due
    out = {"catch_up": catch_up_previous_official(db, day)}
    db.commit()
    if previous_official_missing(db, day):
        out["result_detail"] = "아직 직전 거래일 자료 없음 — 다음 시간에 다시 시도"
        return out
    if _etf_probe_inconclusive(db, day):  # 개장 전 ETF 확인도 연결 문제로 결론이 없었으면 자료가 들어온 지금 한 번 더 본다
        out["etf_probe"] = probe_etf_daily(db, day)
        db.commit()
    out["close_fills"] = fill_pending_close_orders(db, now)
    db.commit()
    out["overdue_settlement"] = settle_overdue(db, day)
    out["late_close_brief"] = late_close_brief(db, day)
    out["evaluation"] = evaluate_due(db, day - timedelta(days=1))
    db.commit()
    return out


# 연결 문제로 결론을 못 낸 ETF 확인 결과(ok·auth_failed·forbidden 등은 결론이 난 것으로 본다)
_ETF_PROBE_RETRY_RESULTS = {"network_error", "error", "skipped"}


def _etf_probe_inconclusive(db: Session, day: date) -> bool:
    pre = db.scalar(select(JobRun).where(JobRun.job_name == "pre_brief", JobRun.slot_key == day.isoformat()))
    probe = ((pre.summary or {}) if pre is not None else {}).get("etf_probe")
    if not isinstance(probe, dict):
        return False  # 개장 전 기록이 없으면 다음 개장 전 작업에 맡긴다
    if probe.get("result") == "skipped" and "KRX 연결 실패" not in str(probe.get("reason", "")):
        return False  # 키 없음·캘린더 미확인 등은 다시 해도 같다
    return probe.get("result") in _ETF_PROBE_RETRY_RESULTS


def probe_etf_daily(db: Session, day: date) -> dict:
    """직전 거래일 KRX ETF 일별 자료를 받아 etf_daily_prices에 저장한다(ETF 검증 경로 2단계, 순자산 상위·기록 중 ETF만).
    결과는 fetch_logs(krx / etf_daily)와 작업 기록에 남긴다. 실패하면 아무것도 쓰지 않고, 개장 전 브리핑은 계속한다."""
    from app.config import get_settings
    from app.providers.krx import KrxDailyProvider
    from app.services.calendar import CalendarUnknown, previous_trading_day
    from app.services.market_data import log_fetch, save_etf_daily
    from app.services.sources import store_raw
    if not get_settings().krx_api_key:
        return {"result": "skipped", "reason": "KRX_API_KEY 없음"}
    try:
        d = previous_trading_day(db, day)
    except CalendarUnknown as e:
        return {"result": "skipped", "reason": f"캘린더 미확인: {e}"}
    if d is None:
        return {"result": "skipped", "reason": "직전 거래일 없음"}
    try:
        res = KrxDailyProvider().etf_daily(d)
    except Exception as e:  # 확인용 호출이 브리핑을 막지 않게 한다
        return {"result": "error", "date": d.isoformat(), "detail": type(e).__name__}
    rows = len(res.data) if res.ok else 0
    raw_sha = store_raw(db, "krx", res.url, res.raw_text or "") if res.ok else None
    log_fetch(db, "krx", "etf_daily", res, record_count=rows, raw_sha=raw_sha)
    out = {"result": res.status.value, "date": d.isoformat(), "rows": rows, "detail": (res.detail or "")[:200]}
    if res.ok:
        out["saved"] = save_etf_daily(db, res.data, "krx", res.url)
    return out


# ETF 지난 날짜 채우기(백필)는 이 날짜보다 앞으로 가지 않는다. 2026년 휴장일 목록은 2026-11-26에 그날 이후 휴장일만
# 등록돼서(추석·한글날 등 지난 휴장일 없음), 그 전 날짜는 캘린더로 거래일인지 확인할 수 없다(평일 = 거래일로 보지 않음).
# 2026년 지난 휴장일까지 KRX 공식 자료로 등록되면 이 날짜를 앞당길 수 있다.
ETF_BACKFILL_FLOOR = date(2026, 11, 26)
ETF_BACKFILL_PER_RUN = 5  # 한 번에 받는 지난 날짜 수(KRX 호출 수·작업 시간 제한)
_BACKFILL_OP = "etf_backfill:"


def etf_backfill_missing(db: Session, day: date) -> list[date] | None:
    """추적오차(E3) 계산 기간(직전 거래일까지 61거래일) 중 ETF 일별 자료가 하루치도 없는 지난 거래일(최근 날짜부터).
    직전 거래일은 개장 전 확인(etf_probe)이 맡으므로 빼고, 이미 백필로 받아 본 날(정상·빈 응답)도 다시 받지 않는다.
    캘린더 미확인이면 None."""
    from app.models import EtfDailyPrice, FetchLog
    from app.services.calendar import previous_trading_day
    from app.services.etf_metrics import TRACKING_DAYS, last_trading_days
    prev = previous_trading_day(db, day)
    if prev is None:
        return None
    window = last_trading_days(db, prev, TRACKING_DAYS + 1)
    if window is None:
        return None
    candidates = [d for d in window if ETF_BACKFILL_FLOOR <= d < prev]
    if not candidates:
        return []
    have = set(db.scalars(select(EtfDailyPrice.trading_date).where(EtfDailyPrice.trading_date.in_(candidates))
                          .distinct()))
    tried = set(db.scalars(select(FetchLog.operation).where(FetchLog.provider == "krx",
                                                            FetchLog.operation.like(_BACKFILL_OP + "%"),
                                                            FetchLog.status.in_(["ok", "empty"]))))
    return [d for d in reversed(candidates) if d not in have and f"{_BACKFILL_OP}{d.isoformat()}" not in tried]


def backfill_etf_daily(db: Session, day: date, max_days: int = ETF_BACKFILL_PER_RUN) -> dict:
    """KRX 공식 ETF 일별 자료를 지난 거래일로 거슬러 하루씩 받아 채운다(이미 기록 중인 ETF만 저장, 새 종목은 늘리지 않음).
    값은 KRX 공식 응답 그대로이고, 없는 날을 추측해 만들지 않는다. 연결 문제가 나면 그 실행에서 멈추고 다음 실행에서 이어 받는다."""
    from app.config import get_settings
    from app.models import EtfDailyPrice
    from app.providers.krx import KrxDailyProvider
    from app.services.market_data import log_fetch, save_etf_daily
    from app.services.sources import store_raw
    if not get_settings().krx_api_key:
        return {"result": "skipped", "reason": "KRX_API_KEY 없음"}
    if db.scalar(select(EtfDailyPrice.id).limit(1)) is None:
        return {"result": "skipped", "reason": "아직 기록 중인 ETF 없음(개장 전 확인이 먼저 저장해야 함)"}
    missing = etf_backfill_missing(db, day)
    if missing is None:
        return {"result": "skipped", "reason": "캘린더 미확인 날짜가 있어 기간을 정할 수 없음"}
    if not missing:
        return {"result": "skipped", "reason": "채울 날짜 없음"}
    provider = KrxDailyProvider()
    done: list[dict] = []
    for d in missing[:max_days]:
        try:
            res = provider.etf_daily(d)
        except Exception as e:  # noqa: BLE001 — 백필이 다른 작업을 막지 않게 한다
            done.append({"date": d.isoformat(), "result": "error", "detail": type(e).__name__})
            break
        rows = len(res.data) if res.ok else 0
        raw_sha = store_raw(db, "krx", res.url, res.raw_text or "") if res.ok else None
        log_fetch(db, "krx", f"{_BACKFILL_OP}{d.isoformat()}", res, record_count=rows, raw_sha=raw_sha)
        item = {"date": d.isoformat(), "result": res.status.value, "rows": rows}
        if res.ok:
            item["saved"] = save_etf_daily(db, res.data, "krx", res.url, top_n=0)
        elif res.status.value == "empty":
            item["note"] = "캘린더상 거래일인데 KRX 응답이 비어 있음 — 휴장일 등록 누락인지 확인 필요"
        db.commit()
        done.append(item)
        if not res.ok and res.status.value != "empty":
            break  # 인증·연결 문제는 다음 실행에서 다시
    return {"days": done, "remaining": len(missing) - sum(1 for x in done if x["result"] in ("ok", "empty"))}


def _etf_backfill_needed(db: Session, day: date) -> bool:
    from app.config import get_settings
    from app.models import EtfDailyPrice
    if not get_settings().krx_api_key:
        return False
    pre = db.scalar(select(JobRun).where(JobRun.job_name == "pre_brief", JobRun.slot_key == day.isoformat()))
    if pre is None or pre.status != "succeeded" or previous_official_missing(db, day):
        return False  # 오늘 자료부터 받고, KRX가 불안정한 날은 미룬다
    if db.scalar(select(EtfDailyPrice.id).limit(1)) is None:
        return False
    return bool(etf_backfill_missing(db, day))


def _job_close(db: Session, day: date, now: datetime) -> dict:
    from app.services.briefings import run_close_brief
    from app.services.evaluation import evaluate_due
    from app.services.market_data import sync_official_daily
    catch_up = catch_up_previous_official(db, day)  # 아침에 아직 미발표였던 직전 거래일 자료도 여기서 한 번 더 확인
    db.commit()
    sync = sync_official_daily(db, day)
    db.commit()
    brief = run_close_brief(db, day)
    db.commit()
    ev = evaluate_due(db, day)
    db.commit()
    from app.services.briefings import watch_codes
    from app.services.flows import collect_flows
    flows = collect_flows(db, watch_codes(db), day, now, confirmed=True)  # 장 종료 후 확정 수급
    db.commit()
    close_fills = fill_pending_close_orders(db, now)
    return {"catch_up": catch_up, "official_sync": sync, "brief": brief, "evaluation": ev, "flows": flows,
            "close_fills": close_fills}


def _job_intraday_audit(db: Session, day: date, now: datetime) -> dict:
    """정시 감사: 원장 무결성 확인과 상태 기록만 한다. 판단·주문·체결을 만들지 않는다."""
    from app.paper.ledger import verify_chain
    results = {}
    for exp in db.scalars(select(Experiment)):
        ok, msg = verify_chain(db, exp.id)
        results[str(exp.id)] = {"chain_ok": ok, "detail": msg, "status": exp.status}
    return {"experiments": results}


def _job_paper_engine(db: Session, day: date, now: datetime) -> dict:
    from app.paper.claude_trader import _claimable
    from app.paper.engine import Engine
    from app.services.briefings import watch_codes
    from app.services.flows import collect_flows
    out = {"flows": collect_flows(db, watch_codes(db), day, now, confirmed=False)}  # 장중 가집계(잠정)
    db.commit()
    engine = Engine(db)
    for exp in db.scalars(select(Experiment).where(Experiment.status.in_(["첫판단대기", "운용중"]),
                                                   Experiment.execution_owner == "engine")):
        if _claimable(db, exp):  # 2026-12-16 결정: 새 방식 실험은 Claude가 직접 운용(가설 규칙 엔진은 손대지 않음)
            out[str(exp.id)] = {"result": "skipped", "reason": "Claude 직접 운용 대상 실험"}
            continue
        lock_name = f"experiment:{exp.id}"
        if not acquire_lock(db, lock_name, ttl_sec=600):
            out[str(exp.id)] = {"result": "skipped", "reason": "다른 작업이 이 실험을 운용 중"}
            continue
        try:
            out[str(exp.id)] = engine.run_cycle(exp)
            db.commit()
        except Exception as e:  # noqa: BLE001
            db.rollback()
            out[str(exp.id)] = {"result": "error", "error": type(e).__name__}
        finally:
            release_lock(db, lock_name)
    return out


def settle_overdue(db: Session, day: date) -> dict:
    """종료일이 이미 지난 '정산대기' 실험을 다시 검증한다(직전 거래일 공식 종가가 아침에 들어온 경우).
    정산 기준은 마감 후 정산과 같다(종료일 KRX 공식 종가). 오늘 끝나는 실험은 건드리지 않고 마감 후 정산에 맡긴다."""
    from app.paper.lifecycle import end_and_settle
    out = {}
    for exp in db.scalars(select(Experiment).where(Experiment.status == "정산대기")):
        if exp.end_date is None or exp.end_date >= day:
            continue
        lock_name = f"experiment:{exp.id}"
        if not acquire_lock(db, lock_name, ttl_sec=600):
            out[str(exp.id)] = {"result": "skipped", "reason": "잠금 중"}
            continue
        try:
            out[str(exp.id)] = end_and_settle(db, exp, day)
            db.commit()
        finally:
            release_lock(db, lock_name)
    return out


def _job_settlement(db: Session, day: date, now: datetime) -> dict:
    from app.paper.lifecycle import end_and_settle
    out = {}
    for exp in db.scalars(select(Experiment).where(Experiment.status.in_(["운용중", "정산대기"]))):
        lock_name = f"experiment:{exp.id}"
        if not acquire_lock(db, lock_name, ttl_sec=600):
            out[str(exp.id)] = {"result": "skipped", "reason": "잠금 중"}
            continue
        try:
            out[str(exp.id)] = end_and_settle(db, exp, day)
            db.commit()
        finally:
            release_lock(db, lock_name)
    return out


def _job_late_close(db: Session, day: date, now: datetime) -> dict:  # noqa: ARG001
    from app.services.briefings import late_close_brief
    return {"late_close_brief": late_close_brief(db, day)}


JOBS: dict[str, JobSpec] = {
    "pre_brief": JobSpec("pre_brief", "개장 전 브리핑", frozenset({"briefing.write", "paper.settle"}), 600, 3, _job_pre_brief),
    "close": JobSpec("close", "장 마감 후 브리핑·공식가격·가설평가",
                     frozenset({"briefing.write", "prices.write", "hypothesis.evaluate"}), 1200, 3, _job_close),
    "intraday_audit": JobSpec("intraday_audit", "장중 감사·동기화", frozenset({"audit.read"}), 300, 2,
                              _job_intraday_audit),
    "paper_engine": JobSpec("paper_engine", "모의판단 엔진", frozenset({"paper.trade"}), 540, 1, _job_paper_engine),
    "settlement": JobSpec("settlement", "마감 후 모의운용 정산", frozenset({"paper.settle"}), 600, 3, _job_settlement),
    "official_retry": JobSpec("official_retry", "직전 거래일 KRX 공식 자료 다시 받기(개장 전 실패 시)",
                              frozenset({"briefing.write", "prices.write", "hypothesis.evaluate", "paper.trade",
                                         "paper.settle"}), 600, 1,
                              _job_official_retry),
    "dart_watch": JobSpec("dart_watch", "DART 공시 감시(위험·주의 경고)", frozenset({"alerts.write"}), 300, 2,
                          _job_dart_watch),
    "late_close": JobSpec("late_close", "휴장일에 직전 거래일 마감 브리핑 발행(자료가 늦게 들어온 경우)",
                          frozenset({"briefing.write"}), 300, 2, _job_late_close),
    "etf_backfill": JobSpec("etf_backfill", "ETF 지난 날짜 공식 자료 채우기(추적오차 계산용)",
                            frozenset({"prices.write"}), 600, 1, lambda db, day, now: backfill_etf_daily(db, day)),
}


# ---------------------------------------------------------------- 실행

def run_job(name: str, slot_key: str, day: date, now: datetime) -> JobRun | None:
    spec = JOBS[name]
    with session_scope() as db:
        run = db.scalar(select(JobRun).where(JobRun.job_name == name, JobRun.slot_key == slot_key))
        if run is not None:
            if run.status in ("succeeded", "skipped"):
                return run  # 멱등성: 같은 슬롯은 다시 실행하지 않음
            if run.status == "running" and run.started_at and run.started_at > utcnow() - timedelta(
                    seconds=spec.timeout_sec * 2):
                return run
            if run.attempts >= spec.max_attempts:
                return run
        else:
            run = JobRun(job_name=name, slot_key=slot_key, status="pending", attempts=0)
            db.add(run)
            try:
                db.flush()
            except IntegrityError:
                return None
        run_id = run.id

    with session_scope() as db:
        if not acquire_lock(db, f"job:{name}", ttl_sec=spec.timeout_sec * 2):
            return None
    try:
        with session_scope() as db:
            run = db.get(JobRun, run_id)
            run.status, run.attempts, run.started_at, run.error = "running", run.attempts + 1, utcnow(), None
        start = utcnow()
        try:
            with session_scope() as db:
                summary = spec.run(db, day, now)
            elapsed = (utcnow() - start).total_seconds()
            with session_scope() as db:
                run = db.get(JobRun, run_id)
                skipped = isinstance(summary, dict) and summary.get("result") == "skipped"
                run.status = "skipped" if skipped else "succeeded"
                run.finished_at = utcnow()
                run.summary = {**(summary if isinstance(summary, dict) else {"value": str(summary)}),
                               "elapsed_sec": round(elapsed, 1),
                               "timeout_exceeded": elapsed > spec.timeout_sec}
        except Exception as e:  # noqa: BLE001
            with session_scope() as db:
                run = db.get(JobRun, run_id)
                run.status, run.finished_at = "failed", utcnow()
                run.error = f"{type(e).__name__}: {e}\n{traceback.format_exc(limit=3)}"[:4000]
        with session_scope() as db:
            return db.get(JobRun, run_id)
    finally:
        with session_scope() as db:
            release_lock(db, f"job:{name}")


def _at(day: date, hhmm: str) -> datetime:
    h, m = hhmm.split(":")
    return datetime.combine(day, time(int(h), int(m)), tzinfo=KST)


def due_slots(db: Session, moment: datetime | None = None) -> list[tuple[str, str]]:
    """지금 실행해야 할 (작업, 슬롯) 목록. 놓친 일일 작업은 같은 날 안에서만 따라잡는다."""
    now = to_kst(moment) if moment else now_kst()
    day = now.date()
    sched = get_setting(db, "schedule")
    info = day_info(db, day)
    out: list[tuple[str, str]] = []
    if info.status == "unknown":
        return out
    if info.is_trading:
        if sched.get("pre_brief_time") and now >= _at(day, sched["pre_brief_time"]):
            out.append(("pre_brief", day.isoformat()))
        if sched.get("close_brief_time") and now >= _at(day, sched["close_brief_time"]):
            out.append(("close", day.isoformat()))
        if sched.get("settlement_time") and now >= _at(day, sched["settlement_time"]):
            out.append(("settlement", day.isoformat()))
        for h in sched.get("intraday_audit_hours", []):
            slot = datetime.combine(day, time(int(h), 0), tzinfo=KST)
            if slot <= now < slot + timedelta(minutes=50):
                out.append(("intraday_audit", slot.strftime("%Y-%m-%dT%H:%M")))
            # 개장 전 작업이 끝났는데도 직전 거래일 공식 자료가 비어 있으면 같은 정시에 한 번 더 받아 본다
            if slot <= now < slot + timedelta(minutes=50) and _official_retry_needed(db, day):
                out.append(("official_retry", slot.strftime("%Y-%m-%dT%H:%M")))
            # ETF 지난 날짜 채우기: 정시마다 몇 날짜씩(오늘 자료를 받은 뒤, 채울 날짜가 남아 있을 때만)
            if slot <= now < slot + timedelta(minutes=50) and _etf_backfill_needed(db, day):
                out.append(("etf_backfill", slot.strftime("%Y-%m-%dT%H:%M")))
        w_start, w_end = sched.get("dart_watch_start"), sched.get("dart_watch_end")
        if w_start and w_end and _at(day, w_start) <= now <= _at(day, w_end):
            step = int(sched.get("dart_watch_interval_min", 30))
            minute = (now.minute // step) * step
            out.append(("dart_watch", now.replace(minute=minute, second=0, microsecond=0).strftime("%Y-%m-%dT%H:%M")))
        if is_in_regular_session(db, now):
            step = int(sched.get("engine_interval_min", 10))
            minute = (now.minute // step) * step
            out.append(("paper_engine", now.replace(minute=minute, second=0, microsecond=0).strftime("%Y-%m-%dT%H:%M")))
    elif _holiday_late_close_needed(db, day):
        # 휴장일·주말: 직전 거래일 KRX 자료가 들어왔는데 그날 마감 브리핑이 보류된 채면 다음 거래일 아침까지 기다리지 않고 낸다
        out.append(("late_close", day.isoformat()))
    return out


def _holiday_late_close_needed(db: Session, day: date) -> bool:
    """거래일이 아닌 날(캘린더로 확인된 휴장일·주말)에, 직전 거래일 마감 브리핑이 아직 없고 KRX 지수 자료는 들어왔는가."""
    from app.services.briefings import latest_published
    from app.services.calendar import CalendarUnknown, previous_trading_day
    from app.services.market_data import latest_official
    try:
        prev = previous_trading_day(db, day)
    except CalendarUnknown:
        return False
    if prev is None or latest_published(db, "close", prev) is not None:
        return False
    return all(latest_official(db, c, prev) is not None for c in ("IDX:KOSPI", "IDX:KOSDAQ"))



def _official_retry_needed(db: Session, day: date) -> bool:
    from app.config import get_settings
    if not get_settings().krx_api_key:
        return False
    pre = db.scalar(select(JobRun).where(JobRun.job_name == "pre_brief", JobRun.slot_key == day.isoformat()))
    if pre is None or not (pre.status == "succeeded"
                           or (pre.status == "failed" and pre.attempts >= JOBS["pre_brief"].max_attempts)):
        return False  # 개장 전 작업이 먼저 받아 보게 둔다
    return previous_official_missing(db, day)


def next_run_times(db: Session, moment: datetime | None = None) -> dict[str, str]:
    now = to_kst(moment) if moment else now_kst()
    sched = get_setting(db, "schedule")
    out = {}
    for name, key in (("pre_brief", "pre_brief_time"), ("close", "close_brief_time"), ("settlement", "settlement_time")):
        if not sched.get(key):
            out[name] = "시각 미설정(관리자 설정 필요)"
            continue
        out[name] = _next_trading_at(db, now, sched[key])
    return out


def _next_trading_at(db: Session, now: datetime, hhmm: str) -> str:
    d = now.date()
    for _ in range(15):
        info = day_info(db, d)
        if info.status == "unknown":
            return f"{d.isoformat()} 이후 캘린더 미확인"
        if info.is_trading and _at(d, hhmm) > now:
            return _at(d, hhmm).strftime("%Y-%m-%d %H:%M KST")
        d += timedelta(days=1)
    return "15일 안에 거래일 없음"
