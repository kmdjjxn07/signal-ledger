"""
Claude 직접 운용(2026-12-16 소유자 결정): 모의투자는 가설 검증과 별개로 'Claude의 투자 실력'을 재는 장치다.

- 판단: Claude 예약 작업(guide/AI_PAPER_TRADING.md)이 장중에 `paper.decision` 제출 파일(author: claude)을 올린다.
  종목 선택·비중·현금 비율·추가매수·매도는 모두 Claude가 정한다. 가설·심층검증 통과 여부와 무관하다.
- 체결: 그날 KRX 공식 종가(official-close-v1). 매수는 '금액'(NAV 대비 비중으로 계산)으로 주문하고, 체결 때 종가로
  살 수 있는 만큼(현금·비용 포함)만 산다. 매도는 보유 수량 대비 비율(10000 = 전량).
- 실제 주문 없음. 차입·공매도 금지(현금 한도·보유 수량 한도는 위험 검증기가 체결 때 다시 확인).
- 성과는 실험 종료일 공식 종가로 계산한 비용 후 수익률(정산)만 본다.
"""
from __future__ import annotations

import uuid
from datetime import datetime, time, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Experiment, Instrument
from app.money import REAL_COST_MODEL
from app.paper.execution import CLOSE_POLICY
from app.paper.ledger import append_event, events, replay
from app.paper.lifecycle import LifecycleError, lock_on_first_decision
from app.services.calendar import day_info
from app.services.etf_research import latest_etf_for_code
from app.services.market_data import latest_official_on_or_before
from app.timeutil import to_kst, utcnow

OWNER = "claude"
CUTOFF = time(15, 20)  # 이 시각(KST) 전에 처리된 판단만 그날 종가로 체결
ACTIVE = ("첫판단대기", "운용중")


class DecisionError(Exception):
    pass


def claude_experiments(db: Session) -> list[Experiment]:
    """Claude가 운용하는 진행 중 실험. 첫 판단 전의 새 방식(실제 비용) 실험은 엔진 소유여도 대상(아래 claim)."""
    out = []
    for exp in db.scalars(select(Experiment).where(Experiment.status.in_(ACTIVE)).order_by(Experiment.id)):
        if exp.execution_owner == OWNER or _claimable(db, exp):
            out.append(exp)
    return out


def _claimable(db: Session, exp: Experiment) -> bool:
    # 2026-12-16 결정 직전에 등록된 새 방식 실험(엔진 소유, 아직 판단 없음)만 Claude 운용으로 넘길 수 있다.
    return (exp.execution_owner == "engine" and exp.cost_model == REAL_COST_MODEL and exp.config_locked_at is None
            and not events(db, exp.id, "decision"))


def _claim(db: Session, exp: Experiment, now: datetime) -> None:
    if exp.execution_owner == OWNER:
        return
    exp.execution_owner = OWNER
    db.flush()
    append_event(db, exp, "lifecycle", {"status": exp.status, "execution_owner": OWNER,
                                        "note": "소유자 결정(2026-12-16): 모의투자는 가설과 별개로 Claude가 직접 운용. "
                                                "첫 판단 전이라 실행 주체를 엔진 → Claude로 기록"}, now, actor="system")


def _clean_orders(raw: object) -> list[dict]:
    if raw in (None, ""):
        return []
    if not isinstance(raw, list) or len(raw) > 20:
        raise DecisionError("orders는 20개 이하 목록이어야 합니다.")
    out, seen = [], set()
    for o in raw:
        if not isinstance(o, dict):
            raise DecisionError("주문은 객체여야 합니다.")
        code = str(o.get("code", "")).strip()
        side = o.get("side")
        reason = str(o.get("reason", "")).strip()
        if side not in ("buy", "sell"):
            raise DecisionError(f"{code}: side는 buy 또는 sell")
        if not reason or len(reason) > 800:
            raise DecisionError(f"{code}: 주문 이유(1~800자)가 필요합니다.")
        if (code, side) in seen:
            raise DecisionError(f"{code}: 같은 방향 주문이 중복됨")
        seen.add((code, side))
        key = "weight_bp" if side == "buy" else "fraction_bp"
        v = o.get(key)
        if not isinstance(v, int) or not 1 <= v <= 10_000:
            raise DecisionError(f"{code}: {key}는 1~10000 정수({'NAV 대비 매수 비중' if side == 'buy' else '보유 수량 대비 매도 비율'})")
        out.append({"code": code, "side": side, key: v, "reason": reason})
    return out


def submit_decision(db: Session, payload: dict, now: datetime | None = None) -> list[str]:
    """paper.decision 처리. 진행 중인 Claude 실험 각각에 같은 판단(비중 기준)을 적용한다."""
    now = now or utcnow()
    now_k = to_kst(now)
    today = now_k.date()
    info = day_info(db, today)
    if not info.is_trading:
        raise DecisionError(f"{today}은 KRX 거래일이 아니거나 캘린더 미확인입니다({info.reason}).")
    if now_k.time() >= CUTOFF:
        raise DecisionError(f"처리 시각 {now_k:%H:%M} — 그날 종가 체결 마감({CUTOFF:%H:%M}) 이후입니다. 다음 거래일에 다시 제출하세요.")
    view = str(payload.get("market_view", "")).strip()
    if not 10 <= len(view) <= 2000:
        raise DecisionError("market_view(시장 판단, 10~2000자)가 필요합니다.")
    orders = _clean_orders(payload.get("orders"))
    cash_reason = str(payload.get("cash_reason", "")).strip()[:800]
    for o in orders:
        inst = db.get(Instrument, o["code"])
        if inst is None:
            raise DecisionError(f"{o['code']}: 종목 마스터에 없는 코드")
        if inst.is_etf and o["side"] == "buy":
            # ETF는 최신 ETF 검증 판(E1~E8)이 '통과'일 때만 새로 산다(guide/ETF_설계.md 5단계).
            # 통과 판정이 레버리지·인버스·합성·선물형·ETN을 막으므로 레버리지 금지도 여기서 지켜진다. 매도(정리)는 막지 않는다.
            rv = latest_etf_for_code(db, o["code"])
            if rv is None or rv.status != "통과":
                state = "검증 판 없음" if rv is None else f"최신 검증 판 #{rv.id} '{rv.status}'"
                raise DecisionError(f"{o['code']}: ETF는 ETF 검증(E1~E8) 통과 후에만 매수할 수 있습니다({state}).")
    exps = claude_experiments(db)
    target_ids = payload.get("experiment_ids")
    if target_ids not in (None, "", "all"):
        if not isinstance(target_ids, list) or not all(isinstance(i, int) for i in target_ids):
            raise DecisionError("experiment_ids는 정수 목록 또는 'all'")
        exps = [e for e in exps if e.id in target_ids]
    if not exps:
        raise DecisionError("Claude가 운용할 진행 중 실험이 없습니다.")
    msgs = []
    for exp in exps:
        msgs.append(_apply(db, exp, today, now, view, orders, cash_reason))
    return msgs


def _apply(db: Session, exp: Experiment, today, now: datetime, view: str, orders: list[dict],  # noqa: ANN001
           cash_reason: str) -> str:
    decision_id = f"C-{exp.id}-{today.isoformat()}"
    if any(e.payload.get("decision_id") == decision_id for e in events(db, exp.id, "decision")):
        raise DecisionError(f"실험 #{exp.id}: 오늘({today}) 판단이 이미 있습니다(하루 한 번).")
    if exp.end_date and today >= exp.end_date:
        return f"실험 #{exp.id}: 운용 종료일 — 새 주문 없음(정산은 종료일 공식 종가)"
    st = replay(db, exp)
    if any(o.get("trade_date") != today.isoformat() for o in st.open_orders.values()):
        raise DecisionError(f"실험 #{exp.id}: 이전 거래일 종가 체결 대기 주문이 있습니다(공식 종가 미발표).")
    prices, missing = {}, []
    for p in st.held:
        row = latest_official_on_or_before(db, p.code, today - timedelta(days=1))
        if row is None:
            missing.append(p.code)
        else:
            prices[p.code] = row.close
    if missing:
        raise DecisionError(f"실험 #{exp.id}: 보유 종목 직전 공식 종가 없음({', '.join(missing)}) — NAV 계산 불가")
    nav = st.nav(prices)
    held = {p.code: p for p in st.held}
    planned = []
    for o in orders:
        if o["side"] == "sell":
            if o["code"] not in held:
                raise DecisionError(f"실험 #{exp.id}: {o['code']} 보유 없음 — 매도 불가(공매도 금지)")
            qty = held[o["code"]].quantity * o["fraction_bp"] // 10_000
            if qty <= 0:
                raise DecisionError(f"실험 #{exp.id}: {o['code']} 매도 수량이 0주")
            planned.append({**o, "quantity": qty})
        else:
            planned.append({**o, "amount_krw": nav * o["weight_bp"] // 10_000})
    _claim(db, exp, now)
    try:
        lock_on_first_decision(db, exp, today, OWNER)
    except LifecycleError as e:
        raise DecisionError(f"실험 #{exp.id}: {e}") from None
    append_event(db, exp, "decision", {
        "decision_id": decision_id, "decisionAt": now.isoformat(), "trading_date": today.isoformat(),
        "decider": "Claude(예약 작업)", "ai_model": "claude", "mode": "claude-close", "market_view": view,
        "nav_estimate": nav, "orders": [{k: v for k, v in o.items()} for o in planned],
        "cash_only_reason": cash_reason if not planned else None, **CLOSE_POLICY}, now, actor=OWNER,
        idempotency_key=f"decision:{decision_id}")
    for o in sorted(planned, key=lambda x: x["side"] != "sell"):  # 매도 먼저(같은 종가에 현금 확보)
        oid = f"O-{uuid.uuid4().hex[:12]}"
        order = {"order_id": oid, "decision_id": decision_id, "code": o["code"], "side": o["side"],
                 "reason": o["reason"], "decisionAt": now.isoformat(), "createdAt": now.isoformat(),
                 "trade_date": today.isoformat(), "executionAt": f"{today.isoformat()} KRX 공식 종가",
                 "invalidation_price": None, "sector": None, "exploration": False, **CLOSE_POLICY}
        if o["side"] == "sell":
            order["quantity"] = o["quantity"]
        else:
            order["amount_krw"], order["weight_bp"] = o["amount_krw"], o["weight_bp"]
        append_event(db, exp, "order", order, now, actor=OWNER, idempotency_key=f"order:{oid}")
    n_buy = sum(1 for o in planned if o["side"] == "buy")
    return (f"실험 #{exp.id}: Claude 판단 기록(매수 {n_buy}건·매도 {len(planned) - n_buy}건, "
            f"{today} 공식 종가로 체결 예정)" if planned else f"실험 #{exp.id}: 오늘은 주문 없음(현금·보유 유지)")


def portfolio_snapshot(db: Session) -> dict:
    """Claude 예약 작업이 읽는 공개 요약(state/paper_claude.json). 모의 원장에서 계산한 값만 넣는다
    (현금·보유 수량·평균 매수가·대기 주문·지난 판단). 시세·NAV 같은 시장 수치는 넣지 않는다."""
    exps = []
    for exp in claude_experiments(db):
        st = replay(db, exp)
        last = max(events(db, exp.id, "decision"), key=lambda e: e.seq, default=None)
        positions = []
        for p in sorted(st.held, key=lambda x: x.code):
            inst = db.get(Instrument, p.code)
            positions.append({"code": p.code, "name": inst.name if inst else None, "quantity": p.quantity,
                              "avg_cost": p.cost_basis // p.quantity})
        exps.append({
            "id": exp.id, "name": exp.name, "status": exp.status, "initial_capital": exp.initial_capital,
            "duration_trading_days": exp.duration_trading_days,
            "start_date": exp.start_date.isoformat() if exp.start_date else None,
            "end_date": exp.end_date.isoformat() if exp.end_date else None,
            "cash": st.cash, "positions": positions,
            "open_orders": [{k: o.get(k) for k in ("code", "side", "amount_krw", "quantity", "trade_date")}
                            for o in st.open_orders.values()],
            "last_decision": None if last is None else {
                "trading_date": last.payload.get("trading_date"), "market_view": last.payload.get("market_view")},
        })
    return {"rule": "Claude 직접 모의운용(가설과 별개). guide/AI_PAPER_TRADING.md 참고. 시세 수치는 넣지 않음.",
            "cutoff_kst": CUTOFF.strftime("%H:%M"), "experiments": exps}
