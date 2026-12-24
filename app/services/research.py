"""
기업 심층검증 (9항목 gate).

항목이 '확인됨'이 되려면: 결론이 작성되어 있고, 작성자가 확인 표시를 했고,
독립 A~C 근거가 2개 이상이어야 한다(origin_key 중복 제거, 기업 자료는 최대 1개로 셈).
통과 조건: 9항목 모두 조사 + 7항목 이상 확인(2026-12-16 소유자 결정, 이전 8) + 핵심 3항목(수익구조·비용 지속성·전환비용) 확인
+ 유동성 확인 + 관리종목·거래정지 아님 + 구조적 적신호 없음.
통과하면 현재 후보(최대 1개)로 지정되고, 이전 후보는 이력으로 남는다.
ETF는 기업용 9항목을 적용하지 않는다(별도 검증 경로 미구현 → 차단).
"""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Instrument, ResearchVersion
from app.services.audit import audit
from app.services.sources import independent_ac_count, load_sources
from app.timeutil import utcnow

ITEMS: list[tuple[str, str]] = [
    ("revenue_model", "수익구조와 전문용어"),
    ("competitors", "경쟁기업 2곳과 차이"),
    ("edge", "그 기업만의 장점과 현재 의미"),
    ("cost_structure", "비용구조"),
    ("cost_durability", "비용구조·현금흐름 지속성"),
    ("customers", "B2B/B2C와 고객 구매 이유"),
    ("market_position", "시장지위·점유율 전략·실효성"),
    ("switching_cost", "고객 전환비용과 경쟁사 대비 순위 추론"),
    ("news", "최근 긍정·부정 뉴스"),
]
ITEM_LABEL = dict(ITEMS)
CORE_ITEMS = ("revenue_model", "cost_durability", "switching_cost")
PASS_MIN_VERIFIED = 7  # 통과에 필요한 확인 항목 수(9개 중). 2026-12-16 소유자 결정으로 8 → 7


class ResearchError(Exception):
    pass


def evaluate_item(db: Session, label: str, it: dict) -> dict:
    """서술 항목 하나: 결론 + 작성자 확인 + 독립 A~C 근거 2개 이상이면 '확인됨'. ETF 검증(E1·E5~E8)도 같은 규칙."""
    conclusion = (it.get("conclusion") or "").strip()
    srcs = load_sources(db, [int(s) for s in it.get("source_ids", [])])
    indep = independent_ac_count(srcs)
    ok = bool(conclusion) and bool(it.get("verified")) and indep >= 2
    reason = None
    if not conclusion:
        reason = "조사 내용 없음"
    elif not it.get("verified"):
        reason = it.get("evidence_note") or "작성자 확인 표시 없음"
    elif indep < 2:
        reason = f"독립 A~C 근거 {indep}개(2개 필요)"
    out = {"label": label, "conclusion": conclusion, "verified": bool(it.get("verified")),
           "source_ids": [s.id for s in srcs], "independent_sources": indep, "fully_verified": ok, "reason": reason}
    if it.get("evidence"):
        out["evidence"] = it["evidence"]
    return out


def evaluate_items(db: Session, items: dict) -> dict:
    per_item, investigated, verified = {}, 0, 0
    for key, label in ITEMS:
        per_item[key] = evaluate_item(db, label, items.get(key) or {})
        investigated += bool(per_item[key]["conclusion"])
        verified += per_item[key]["fully_verified"]
    return {"items": per_item, "investigated": investigated, "fully_verified": verified}


def submit_research(db: Session, code: str, payload: dict, actor: str) -> ResearchVersion:
    inst = db.get(Instrument, code)
    if inst is None:
        raise ResearchError("종목 마스터에 없는 코드입니다. KRX 공식 데이터를 먼저 동기화하세요.")
    if inst.is_etf or code.startswith("IDX:"):
        raise ResearchError("ETF·지수에는 기업용 9항목 검증을 적용하지 않습니다(별도 검증 경로 미구현).")
    ev = evaluate_items(db, payload.get("items") or {})
    red_flags = [str(f).strip() for f in payload.get("red_flags", []) if str(f).strip()]
    liquidity_ok = payload.get("liquidity_ok")
    failed: list[str] = []
    if ev["investigated"] < 9:
        failed.append(f"9항목 중 {ev['investigated']}개만 조사됨")
    if ev["fully_verified"] < PASS_MIN_VERIFIED:
        failed.append(f"확인된 항목 {ev['fully_verified']}개({PASS_MIN_VERIFIED}개 이상 필요)")
    core_ok = all(ev["items"][k]["fully_verified"] for k in CORE_ITEMS)
    if not core_ok:
        failed.append("핵심 항목 미통과: " + ", ".join(ITEM_LABEL[k] for k in CORE_ITEMS
                                                      if not ev["items"][k]["fully_verified"]))
    if liquidity_ok is not True:
        failed.append("유동성 확인 안 됨")
    if inst.managed_issue:
        failed.append("관리종목·거래정지 등 위험 표시")
    if red_flags:
        failed.append("구조적 적신호: " + "; ".join(red_flags))
    passed = not failed
    next_checks = [str(x).strip() for x in payload.get("next_checks", []) if str(x).strip()]
    if not passed and not next_checks:
        raise ResearchError("미통과 검증에는 다음에 확인할 구체적인 자료(보고서·주석·계약·고객 근거)를 적어야 합니다.")
    rv = ResearchVersion(code=code, checked_at=utcnow(), items=ev["items"], red_flags=red_flags,
                         liquidity_ok=liquidity_ok, status="통과" if passed else "관찰 보류", core_passed=core_ok,
                         fully_verified_items=ev["fully_verified"], failed_reasons=failed, next_checks=next_checks,
                         is_current_candidate=False, created_by=actor)
    db.add(rv)
    db.flush()
    if passed:
        for other in db.scalars(select(ResearchVersion).where(ResearchVersion.is_current_candidate)):
            other.is_current_candidate = False
        rv.is_current_candidate = True
        db.flush()
    audit(db, actor, "research.submit", code, {"status": rv.status, "version_id": rv.id})
    return rv


def current_candidate(db: Session) -> ResearchVersion | None:
    return db.scalar(select(ResearchVersion).where(ResearchVersion.is_current_candidate).limit(1))


def latest_for_code(db: Session, code: str) -> ResearchVersion | None:
    return db.scalar(select(ResearchVersion).where(ResearchVersion.code == code)
                     .order_by(ResearchVersion.id.desc()).limit(1))


def history_for_code(db: Session, code: str) -> list[ResearchVersion]:
    return list(db.scalars(select(ResearchVersion).where(ResearchVersion.code == code)
                           .order_by(ResearchVersion.id.desc())))


HOLD_CATEGORIES = (("no_conclusion", "조사 내용 없음"), ("not_verified", "작성자가 확인 못 함"),
                   ("few_sources", "독립 근거 2개 미만"))


def _item_category(it: dict) -> str | None:
    if it.get("fully_verified"):
        return None
    if not (it.get("conclusion") or "").strip():
        return "no_conclusion"
    if not it.get("verified"):
        return "not_verified"
    return "few_sources"


def hold_reason_stats(versions: list) -> dict:
    """심층검증 판들에서 항목별 미확인 빈도와 이유를 집계한다(가이드 개선 근거용, 기준은 바꾸지 않음).

    versions: ResearchVersion 목록(또는 items·status 속성을 가진 객체).
    """
    per_item = {key: {"key": key, "label": label, "unverified": 0, "core": key in CORE_ITEMS,
                      **{c: 0 for c, _ in HOLD_CATEGORIES}} for key, label in ITEMS}
    total = held = 0
    for v in versions:
        total += 1
        held += v.status != "통과"
        items = v.items or {}
        for key, _ in ITEMS:
            cat = _item_category(items.get(key) or {})
            if cat:
                per_item[key]["unverified"] += 1
                per_item[key][cat] += 1
    rows = sorted(per_item.values(), key=lambda r: (-r["unverified"], [k for k, _ in ITEMS].index(r["key"])))
    for r in rows:
        r["rate"] = round(r["unverified"] * 100 / total) if total else None
    return {"total": total, "held": held, "rows": rows, "categories": list(HOLD_CATEGORIES)}
