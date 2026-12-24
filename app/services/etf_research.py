"""
ETF 검증 판(설계 guide/ETF_설계.md 3장, 5장 4단계). 기업 9항목(research.py)과 섞지 않는다.

- 서술 항목 E1(기초지수·투자 목표)·E5(총보수)·E6(구성 집중도)·E7(상장폐지 위험)·E8(촉매·논리)는
  기업 항목과 같은 규칙으로 '확인됨'을 정한다(결론 + 작성자 확인 + 독립 A~C 근거 2개).
- 숫자 항목 E2(괴리율)·E3(추적오차)·E4(유동성·규모)는 실행기가 KRX 공식 ETF 일별 자료로 직접 계산한다.
  제출자가 적은 숫자는 받지 않는다. 자료가 모자라면 '관찰 보류'(통과로 보지 않음).
- E7은 서술 확인과 함께 순자산 50억 원 미만(거래소 상장폐지 기준)을 실행기가 직접 본다.
- 레버리지·인버스·합성·선물형·ETN은 영구 차단(절대 규칙: 차입·레버리지 없음). 이름이 아니라 E1 구조 정보로 판단.
- 통과: E1·E2·E3·E4·E7·E8 모두 통과(E5·E6은 기록만). 아직 가설·모의투자에는 연결하지 않는다(5단계).
"""
from __future__ import annotations

from datetime import date

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import EtfDailyPrice, EtfResearchVersion, Instrument
from app.services.audit import audit
from app.services.etf_metrics import liquidity, numeric_checks
from app.services.research import ResearchError, evaluate_item
from app.timeutil import utcnow

ETF_ITEMS: list[tuple[str, str]] = [
    ("E1", "기초지수·투자 목표"),
    ("E5", "총보수"),
    ("E6", "구성 집중도"),
    ("E7", "상장폐지 위험"),
    ("E8", "촉매·논리"),
]
ETF_ITEM_LABEL = dict(ETF_ITEMS)
NUMERIC_LABEL = {"E2": "괴리율", "E3": "추적오차", "E4": "유동성·규모"}
REQUIRED = ("E1", "E2", "E3", "E4", "E7", "E8")
DELISTING_NET_ASSETS = 5_000_000_000  # 순자산 50억 원 미만이면 거래소 상장폐지 기준 해당

PROFILE_FIELDS = ("product", "multiple", "inverse", "replication", "futures_based", "underlying")


def normalize_profile(raw) -> dict:  # noqa: ANN001
    """E1 구조 정보. 알 수 없는 값은 None으로 둔다(추측하지 않음)."""
    raw = raw if isinstance(raw, dict) else {}

    def _bool(v):  # noqa: ANN001, ANN202
        if isinstance(v, bool):
            return v
        if str(v).strip().lower() in ("true", "1", "yes", "예"):
            return True
        if str(v).strip().lower() in ("false", "0", "no", "아니오"):
            return False
        return None

    product = str(raw.get("product") or "").strip().upper() or None
    try:
        multiple = float(raw["multiple"]) if raw.get("multiple") not in (None, "") else None
    except (TypeError, ValueError):
        multiple = None
    replication = str(raw.get("replication") or "").strip().lower() or None
    underlying = str(raw.get("underlying") or "").strip().lower() or None
    return {"product": product if product in ("ETF", "ETN") else None,
            "multiple": multiple,
            "inverse": _bool(raw.get("inverse")) if raw.get("inverse") is not None else None,
            "replication": replication if replication in ("physical", "synthetic") else None,
            "futures_based": _bool(raw.get("futures_based")) if raw.get("futures_based") is not None else None,
            "underlying": underlying if underlying in ("domestic", "overseas") else None}


def blocked_reasons(profile: dict) -> list[str]:
    """영구 차단 사유(하나라도 있으면 검증 대상이 아님)."""
    out = []
    if profile.get("product") == "ETN":
        out.append("ETN(증권사 신용 위험 상품)")
    if profile.get("multiple") is not None and profile["multiple"] != 1:
        out.append(f"레버리지 배수 {profile['multiple']:g}배(1배만 허용)")
    if profile.get("inverse") is True:
        out.append("인버스")
    if profile.get("replication") == "synthetic":
        out.append("합성(스왑)")
    if profile.get("futures_based") is True:
        out.append("선물형")
    return out


def latest_data_date(db: Session, code: str) -> date | None:
    return db.scalar(select(func.max(EtfDailyPrice.trading_date)).where(EtfDailyPrice.code == code))


def submit_etf_research(db: Session, code: str, payload: dict, actor: str) -> EtfResearchVersion:
    inst = db.get(Instrument, code)
    if inst is None:
        raise ResearchError("종목 마스터에 없는 코드입니다. KRX 공식 데이터를 먼저 동기화하세요.")
    if not inst.is_etf:
        raise ResearchError("ETF가 아닌 종목에는 ETF 검증(E1~E8)을 쓰지 않습니다. 기업 9항목 검증을 쓰세요.")
    profile = normalize_profile(payload.get("profile"))
    raw_items = payload.get("items") or {}
    items = {k: evaluate_item(db, label, raw_items.get(k) or {}) for k, label in ETF_ITEMS}
    failed: list[str] = []
    auto_next: list[str] = []

    blocked = blocked_reasons(profile)
    if blocked:
        failed.append("영구 차단 대상: " + ", ".join(blocked))

    e1_ok = items["E1"]["fully_verified"]
    missing = [f for f in PROFILE_FIELDS if profile.get(f) is None]
    if e1_ok and missing:
        e1_ok = False
        items["E1"]["reason"] = "구조 정보 부족: " + ", ".join(missing)
    overseas = (profile["underlying"] == "overseas") if e1_ok else None

    as_of = latest_data_date(db, code)
    if as_of is None:
        numeric = {k: {"result": "insufficient", "reason": "KRX 공식 ETF 일별 자료 없음"} for k in NUMERIC_LABEL}
    else:
        numeric = numeric_checks(db, code, as_of, overseas=overseas)
    # E7 자동 확인: 마지막 공식 순자산이 상장폐지 기준 미만인지
    q = liquidity(db, code, as_of) if as_of else {"status": "insufficient", "reason": "자료 없음"}
    if q.get("status") == "ok":
        small = q["net_assets"] < DELISTING_NET_ASSETS
        numeric["E7_auto"] = {"result": "fail" if small else "pass", "net_assets": q["net_assets"],
                              "limit": DELISTING_NET_ASSETS}
    else:
        numeric["E7_auto"] = {"result": "insufficient", "reason": q.get("reason")}

    if not e1_ok:
        failed.append("E1 기초지수·투자 목표 미확인" + (f"({items['E1']['reason']})" if items["E1"]["reason"] else ""))
    for k, label in NUMERIC_LABEL.items():
        r = numeric[k]
        if r["result"] == "fail":
            failed.append(f"{k} {label} 기준 미달")
        elif r["result"] != "pass":
            failed.append(f"{k} {label} 판정 보류: {r.get('reason') or '자료 부족'}")
            if as_of is None:
                auto_next.append("E2~E4: 이 ETF의 KRX 공식 일별 자료가 아직 저장되지 않음 — 저장이 시작된 뒤 다시 검증")
            elif r.get("status") == "ok":  # 값은 계산됐고 E1(국내/해외) 확인만 남음
                auto_next.append(f"{k} {label}: E1에서 국내/해외 지수 구분을 확인한 뒤 다시 검증")
            else:
                auto_next.append(f"{k} {label}: KRX 공식 자료가 더 쌓이면 다시 검증({r.get('reason') or '자료 부족'})")
    if numeric["E7_auto"]["result"] == "fail":
        failed.append("E7 순자산 50억 원 미만(상장폐지 기준 해당)")
    elif not items["E7"]["fully_verified"] or numeric["E7_auto"]["result"] != "pass":
        failed.append("E7 상장폐지 위험 미확인")
    if not items["E8"]["fully_verified"]:
        failed.append("E8 촉매·논리 미확인")

    status = "차단" if blocked else ("통과" if not failed else "관찰 보류")
    next_checks = [str(x).strip() for x in payload.get("next_checks", []) if str(x).strip()]
    if status == "관찰 보류":
        next_checks += [x for x in dict.fromkeys(auto_next) if x not in next_checks]
        if not next_checks:
            raise ResearchError("미통과 검증에는 다음에 확인할 구체적인 자료(투자설명서·운용사 공시 등)를 적어야 합니다.")
    rv = EtfResearchVersion(code=code, checked_at=utcnow(), as_of=as_of, profile=profile, items=items,
                            numeric=numeric, status=status, failed_reasons=failed, next_checks=next_checks,
                            created_by=actor)
    db.add(rv)
    db.flush()
    audit(db, actor, "research.submit_etf", code, {"status": status, "version_id": rv.id})
    return rv


def latest_etf_for_code(db: Session, code: str) -> EtfResearchVersion | None:
    return db.scalar(select(EtfResearchVersion).where(EtfResearchVersion.code == code)
                     .order_by(EtfResearchVersion.id.desc()).limit(1))
