"""
첫 화면(오늘의 브리핑) 위쪽 요약 카드·검증 진행·후보·일정에 쓰는 값.

모두 이미 기록된 자료에서만 만든다. 값이 없으면 None/빈 목록으로 두고 화면이 '확인 안 됨'으로 보여 준다
(추측해서 채우지 않음).
"""
from __future__ import annotations

import json
import os
from datetime import date, datetime, timedelta
from decimal import Decimal
from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Alert, Experiment, Instrument, JobRun, OfficialPrice, ResearchVersion
from app.services.market_data import latest_official
from app.services.research import ITEMS, PASS_MIN_VERIFIED
from app.services.settings_store import get_setting

ROOT = Path(__file__).resolve().parents[2]
INDEXES = (("IDX:KOSPI", "코스피"), ("IDX:KOSDAQ", "코스닥"))
ACTIVE_EXPERIMENT = ("등록", "첫판단대기", "운용중", "정산대기")
# Claude 예약 작업(저장소 밖에서 실행, guide/AI_RESEARCH.md·AI_NEWS_CHECK.md). 평일만 돈다.
AI_SCHEDULE = (("11:17", "AI 장중 뉴스 점검"), ("14:17", "AI 장중 뉴스 점검"), ("14:37", "AI 모의투자 판단"),
               ("16:48", "AI 심층 조사"))


def _state_dir() -> Path:
    return Path(os.environ.get("SL_RESEARCH_DIR") or os.environ.get("SL_STATE_DIR") or (ROOT / "state"))


def _index_value(row: OfficialPrice) -> str:
    if row.scale == 100:
        return f"{row.close // 100:,}.{row.close % 100:02d}"
    return f"{row.close:,}"


def index_cards(db: Session, today: date) -> list[dict]:
    """코스피·코스닥 최근 공식 종가 2개로 등락률을 계산한다. 직전 값이 없으면 등락률은 None."""
    out = []
    for code, label in INDEXES:
        dates = list(db.scalars(select(OfficialPrice.trading_date).where(
            OfficialPrice.code == code, OfficialPrice.trading_date <= today)
            .group_by(OfficialPrice.trading_date).order_by(OfficialPrice.trading_date.desc()).limit(2)))
        row = latest_official(db, code, dates[0]) if dates else None
        prev = latest_official(db, code, dates[1]) if len(dates) > 1 else None
        card = {"code": code, "label": label, "row": row, "value": None, "change": None, "trading_value_jo": None}
        if row is not None:
            card["value"] = _index_value(row)
            if prev is not None and prev.close and prev.scale == row.scale:
                card["change"] = (Decimal(row.close - prev.close) * 100 / Decimal(prev.close)).quantize(Decimal("0.01"))
            if row.trading_value is not None:
                card["trading_value_jo"] = (Decimal(row.trading_value) / Decimal(10 ** 12)).quantize(Decimal("0.01"))
        out.append(card)
    return out


def paper_card(db: Session) -> dict:
    active = list(db.scalars(select(Experiment).where(Experiment.status.in_(ACTIVE_EXPERIMENT))
                             .order_by(Experiment.id.desc())))
    total = db.scalar(select(func.count()).select_from(Experiment)) or 0
    return {"active": active, "total": total}


def alert_card(db: Session, today: date, days: int = 7) -> dict:
    since = today - timedelta(days=days)
    rows = list(db.scalars(select(Alert).order_by(Alert.id.desc()).limit(200)))
    recent = [a for a in rows if a.detected_at and a.detected_at.date() >= since]
    return {"days": days, "count": len(recent), "latest": recent[0] if recent else None}


def research_progress(db: Session, limit: int = 6) -> dict:
    """종목별 최신 심층검증 판의 확인 항목 수. 최근 판 순서."""
    latest_ids = select(func.max(ResearchVersion.id)).group_by(ResearchVersion.code)
    rows = list(db.scalars(select(ResearchVersion).where(ResearchVersion.id.in_(latest_ids))
                           .order_by(ResearchVersion.id.desc()).limit(limit)))
    names = {i.code: i.name for i in db.scalars(select(Instrument).where(
        Instrument.code.in_([r.code for r in rows])))} if rows else {}
    total_items = len(ITEMS)
    items = [{"code": r.code, "name": names.get(r.code, r.code), "verified": r.fully_verified_items,
              "pct": round(100 * r.fully_verified_items / total_items, 1), "status": r.status,
              "checked_at": r.checked_at} for r in rows]
    passed = db.scalar(select(func.count()).select_from(ResearchVersion).where(ResearchVersion.status == "통과")) or 0
    return {"items": items, "total_items": total_items, "threshold": PASS_MIN_VERIFIED,
            "threshold_pct": round(100 * PASS_MIN_VERIFIED / total_items, 1), "passed": passed}


def candidates(limit: int = 5) -> dict | None:
    """state/candidates.json(거래대금 상위, 순위만 공개) 앞부분. 파일이 없거나 깨졌으면 None."""
    p = _state_dir() / "candidates.json"
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
        rows = data["candidates"][:limit]
    except (OSError, ValueError, KeyError, TypeError):
        return None
    return {"as_of": data.get("as_of"), "rule": data.get("rule"), "rows": rows}


def schedule(db: Session, trading_day: bool) -> list[tuple[str, str]]:
    if not trading_day:
        return []
    sched = get_setting(db, "schedule")
    rows = []
    for key, label in (("pre_brief_time", "개장 전 브리핑"), ("close_brief_time", "장 마감 후 브리핑"),
                       ("settlement_time", "판정·정산")):
        if sched.get(key):
            rows.append((sched[key], label))
    rows += list(AI_SCHEDULE)
    return sorted(rows)


def next_schedule(db: Session, now_kst: datetime, horizon_days: int = 14) -> dict:
    """다음 예정 작업. 거래소 캘린더로 확인된 다음 거래일의 일정만 보여 준다.

    오늘이 거래일이면 지금 이후 일정을, 아니면 다음 거래일 일정을 고른다. 중간에 캘린더가 확인되지 않은
    날짜를 만나면 거기서 멈추고 이유를 돌려준다(평일이라고 거래일로 보지 않음).
    """
    from app.services.calendar import day_info
    today = now_kst.date()
    hhmm = now_kst.strftime("%H:%M")
    for i in range(horizon_days + 1):
        d = today + timedelta(days=i)
        info = day_info(db, d)
        if info.status == "unknown":
            return {"day": None, "rows": [], "note": f"{d.isoformat()}부터는 {info.reason}이라 다음 일정을 정할 수 없습니다."}
        if not info.is_trading:
            continue
        rows = schedule(db, True)
        if i == 0:
            rows = [r for r in rows if r[0] > hhmm]
        if rows:
            note = info.reason if info.reason.startswith("특별") else ""
            return {"day": d, "rows": rows, "note": note}
    return {"day": None, "rows": [], "note": f"앞으로 {horizon_days}일 안에 확인된 거래일이 없습니다."}


def calendar_status(db: Session, today: date) -> list[dict]:
    """올해·내년 거래소 캘린더가 공식 자료로 등록됐는지. 12월에 내년이 없으면 경고로 표시한다."""
    from app.models import CalendarYear
    out = []
    for year in (today.year, today.year + 1):
        row = db.get(CalendarYear, year)
        ok = bool(row and row.confirmed)
        warn = not ok and (year == today.year or today.month == 12)
        out.append({"year": year, "ok": ok, "warn": warn, "source_url": row.source_url if ok and row else None})
    return out


def last_run(db: Session):  # noqa: ANN201
    return db.scalar(select(func.max(JobRun.finished_at)))
