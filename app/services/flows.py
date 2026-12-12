"""
당일 종목별 투자자 수급 수집·저장(KIS). 잠정(가집계)과 확정을 구분해 append-only로 쌓는다.
같은 값이 다시 오면 저장하지 않는다(가집계는 하루 4~5번만 바뀐다).
"""
from __future__ import annotations

from datetime import date, datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import InvestorFlow
from app.providers.flows import get_flow_provider, validate_flow_record
from app.services.market_data import log_fetch
from app.timeutil import KST

ESTIMATE_START = (9, 30)  # 첫 가집계(외국인) 입력 시각 이전에는 조회하지 않는다


def _store(db: Session, rec: dict, provider: str, grade: str) -> bool:
    last = db.scalar(select(InvestorFlow).where(
        InvestorFlow.code == rec["code"], InvestorFlow.trading_date == rec["trading_date"],
        InvestorFlow.scope == rec["scope"], InvestorFlow.investor_type == rec["investor_type"])
        .order_by(InvestorFlow.id.desc()).limit(1))
    if last is not None and last.net_qty == rec["net_qty"] and last.is_provisional == rec["is_provisional"]:
        return False
    checked = rec["checked_at"].astimezone(timezone.utc).replace(tzinfo=None)  # 저장은 UTC naive
    db.add(InvestorFlow(code=rec["code"], trading_date=rec["trading_date"], checked_at=checked, scope=rec["scope"],
                        investor_type=rec["investor_type"], net_qty=rec["net_qty"], unit=rec["unit"],
                        provider=provider, grade=grade, is_provisional=rec["is_provisional"],
                        raw_sha256=rec["raw_sha256"], note=rec.get("note")))
    db.flush()
    return True


def collect_flows(db: Session, codes: list[str], day: date, now: datetime, confirmed: bool) -> dict:
    """confirmed=False: 장중 가집계(09:30 이후), True: 장 종료 후 확정치."""
    provider = get_flow_provider()
    kind = "confirmed" if confirmed else "estimate"
    if provider.name == "flows-unconfigured":
        return {"result": "skipped", "reason": "KIS 키 없음"}
    if not confirmed and (now.astimezone(KST).hour, now.astimezone(KST).minute) < ESTIMATE_START:
        return {"result": "skipped", "reason": "09:30 첫 가집계 입력 전"}
    out = {}
    for code in sorted(set(codes)):
        res = provider.fetch_confirmed(code, day, now) if confirmed else provider.fetch_estimate(code, day, now)
        saved = 0
        if res.ok:
            for rec in res.data:
                reason = validate_flow_record(rec, code, day)
                if reason:
                    out[code] = f"부적격: {reason}"
                    break
                saved += _store(db, rec, provider.name, provider.grade)
        log_fetch(db, provider.name, f"flows_{kind}:{code}", res, record_count=saved,
                  raw_sha=(res.data[0]["raw_sha256"] if res.ok and res.data else None))
        out.setdefault(code, f"{res.status.value} (저장 {saved})")
    return {"result": "ok", "kind": kind, "codes": out}
