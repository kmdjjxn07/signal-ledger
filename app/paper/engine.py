"""
모의판단 엔진 (실험별 단일 executionOwner = "engine").

역할 분리
1) 수집기: 후보별 공개 자료(공식가격·거래대금·당일 수급·촉매 출처)를 모은다.
2) 판단기: AI가 후보(서로 다른 업종, 최대 3개)를 비교해 구조화된 제안을 낸다.
3) 위험 검증기: 서버 코드(app/paper/risk.py)가 최종 판정한다.
4) 체결기: 결정 이후 첫 적격 원본 관측으로만 체결(app/paper/execution.py).

운영 방식(mode)
- intraday: 장중 원본 시세(KIS 또는 확정된 네이버)가 있을 때. 결정 직후 120초 안의 관측으로 즉시 체결.
- daily   : 장중 시세가 없을 때(계좌 없음). 하루 한 번 판단하고, 그날 KRX 공식 종가로 체결(다음 날 아침 기록).
            장중에는 위험 경고(DART 공시·AI 뉴스 점검)가 새로 잡힌 보유 종목만 그날 종가 매도 주문을 낸다.

데이터 공급자 미연결·접근 실패는 투자판단이 아니라 운영 오류(ops_error)로 기록하며,
이 경우 판단 사건을 만들지 않으므로 실험의 시작일·config도 잠기지 않는다.
정시 감사 작업은 이 모듈을 호출하지 않는다(판단·주문·체결 생성 권한 없음).
"""
from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import date, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Experiment, Hypothesis, Instrument, InvestorFlow, ResearchVersion
from app.providers.flows import ACCEPTED_SCOPES as FLOW_SCOPES
from app.paper import risk
from app.paper.execution import CLOSE_POLICY, POLICY, Clock, execute_immediate, fill_close_orders
from app.paper.ledger import PaperViolation, append_event, events, replay
from app.paper.lifecycle import LifecycleError, lock_on_first_decision
from app.providers.ai import GeminiProvider
from app.services.calendar import is_in_regular_session
from app.services.market_data import latest_official_on_or_before, paper_close_on_or_before
from app.services.settings_store import get_setting
from app.services.sources import independent_ac_count, load_sources
from app.timeutil import to_kst

ACTOR = "engine"
AXES = ("catalyst", "improvement", "flow", "relative_strength", "macro_fit")

AI_SCHEMA = {
    "type": "object",
    "properties": {
        "compared": {"type": "array", "items": {"type": "object", "properties": {
            "code": {"type": "string"},
            "scores": {"type": "object", "properties": {a: {"type": "integer"} for a in AXES}},
            "action": {"type": "string", "enum": ["buy", "pass"]},
            "catalyst": {"type": "string"}, "not_priced_reason": {"type": "string"},
            "counter_scenario": {"type": "string"}, "invalidation_condition": {"type": "string"},
            "invalidation_price": {"type": "integer"}, "next_check": {"type": "string"},
            "event_risk": {"type": "string"}, "reward_scenario_pct": {"type": "number"},
            "target_weight_bp": {"type": "integer"}}}},
        "position_reviews": {"type": "array", "items": {"type": "object", "properties": {
            "code": {"type": "string"}, "thesis_status": {"type": "string", "enum": ["유지", "강화", "약화", "무효화"]},
            "catalyst_progress": {"type": "string"}, "remaining_risks": {"type": "string"},
            "sell": {"type": "boolean"}}}},
        "cash_only_reason": {"type": "string"},
    },
    "required": ["compared", "position_reviews"],
}


RULES_ID = "rules-hypothesis-v2"  # v2(2026-12-16): 가격 손절 없음·하락 시 추가매수·현금 일부 남김


def rule_decide(db: Session, compared: list, st, prices: dict, cfg: dict, quote, now, daily: bool = False) -> dict:  # noqa: ANN001
    """규칙 기반 판단(AI 판단기 대체). 같은 입력이면 항상 같은 결론.
    - 매수: 비교 후보 중 '상승' 활성 가설(점수는 가설 발행 때 기록된 5축 점수 그대로)이 있는 종목.
      손절선 = 직전 KRX 공식 종가 × (1 - stop_loss_bp), 기대 시나리오 = reward_bp.
    - 매도: 보유 종목의 가설이 활성이 아니게 됐을 때(사실 기반 무효화·판정 종료). 위험 경고 매도는 _apply에서 공통 처리.
      가격 손절(직전 종가·현재가가 손절선 이하)은 price_stop_enabled일 때만(2026-12-16부터 기본 꺼짐: 성과는 종료일 수익률로만 본다).
      손절선 가격은 기록용 참고값으로만 남는다.
    - 추가매수: 이미 가진 종목의 가설이 살아 있고 직전 공식 종가가 평균 매수가보다 add_on_drop_bp 이상 낮으면
      남은 현금의 add_on_cash_bp만큼 더 산다. 평균 매수가가 내려가므로 다시 그만큼 더 떨어져야 다음 추가매수.
    - 처음 매수: 종목당 상한 없이, initial_deploy_bp(자산 대비)를 보유 종목 수 + 오늘 새 Core 후보 수로 똑같이 나눈다."""
    stop_bp, reward_bp = int(cfg.get("stop_loss_bp", 800)), int(cfg.get("reward_bp", 1600))
    price_stop = bool(cfg.get("price_stop_enabled", False))
    held = {p.code: p for p in st.held}
    nav = st.nav(prices)
    compared_out = []
    for c in compared:
        h = db.scalar(select(Hypothesis).where(Hypothesis.uid == c.thesis_id)) if c.thesis_id else None
        if h is None or h.direction != "up" or h.status not in ("활성", "중기추적") or not c.official_close:
            compared_out.append({"code": c.code, "scores": {a: 0 for a in AXES}, "action": "pass"})
            continue
        scores = {a: int((h.score_breakdown or {}).get(a, 0)) for a in AXES}
        inval_price = c.official_close * (10_000 - stop_bp) // 10_000
        add_on_bp = 0
        if c.code in held:
            p = held[c.code]
            drop_bp = int(cfg.get("add_on_drop_bp", 1000))
            avg = p.cost_basis / p.quantity if p.quantity else 0
            if not (avg and c.official_close <= avg * (10_000 - drop_bp) / 10_000 and nav and st.cash > 0):
                compared_out.append({"code": c.code, "scores": scores, "action": "pass"})  # 보유 유지
                continue
            add_on_bp = max(1, st.cash * int(cfg.get("add_on_cash_bp", 5000)) // nav)
        compared_out.append({
            "code": c.code, "scores": scores, "action": "buy", "catalyst": h.catalyst,
            "not_priced_reason": h.not_priced_reason, "counter_scenario": h.counter_scenario,
            "invalidation_condition": f"{h.invalidation} / 또는 {inval_price:,}원(직전 공식 종가 -{stop_bp / 100:g}%) 이하",
            "invalidation_price": inval_price, "next_check": h.next_check,
            "event_risk": f"가설 반대 시나리오: {h.counter_scenario}", "reward_scenario_pct": reward_bp / 100,
            "target_weight_bp": add_on_bp, "core": h.quality_tier == "Core" and not add_on_bp,
            "add_on": bool(add_on_bp)})
    # 비중(2026-12-16 소유자 결정): 종목당 상한 없이, 이미 가진 종목과 오늘 살 Core 후보 수로 자산을 똑같이 나눈다.
    # 후보가 1개뿐이고 보유가 없으면 그 종목에 전부(현금·손실 한도·업종 한도 검사는 그대로 적용). 탐색 후보는 0 → 탐색 비중 범위.
    core_buys = [c for c in compared_out if c["action"] == "buy" and c.pop("core", False)]
    for c in compared_out:
        c.pop("core", None)
    deploy_bp = int(cfg.get("initial_deploy_bp", 7000))
    for c in core_buys:
        c["target_weight_bp"] = deploy_bp // (len(core_buys) + len(st.held))
    reviews = []
    for p in st.held:
        h = db.scalar(select(Hypothesis).where(Hypothesis.uid == p.thesis_id)) if p.thesis_id else None
        status, sell, progress = "유지", False, "가설 활성"
        price = None
        if h is None or h.status not in ("활성", "중기추적"):
            status, sell, progress = "무효화", True, f"가설 상태: {h.status if h else '없음'}"
        elif daily:
            price = prices.get(p.code)
            if price_stop and price and p.invalidation_price and price <= p.invalidation_price:
                status, sell, progress = "무효화", True, f"직전 공식 종가 {price:,}원 ≤ 손절선 {p.invalidation_price:,}원"
        else:
            q = quote.fetch(p.code) if quote is not None else None
            price = (q.data or {}).get("price") if (q is not None and q.ok and isinstance(q.data, dict)) else None
            if price_stop and price and p.invalidation_price and price <= p.invalidation_price:
                status, sell, progress = "무효화", True, f"장중 현재가 {price:,}원 ≤ 손절선 {p.invalidation_price:,}원"
        tp_bp = int(cfg.get("take_profit_bp", 0) or 0)  # 0이면 익절 규칙 꺼짐(기본). 켜는 것은 소유자 결정.
        if not sell and tp_bp > 0 and price and p.quantity:
            avg = p.cost_basis / p.quantity
            if price >= avg * (1 + tp_bp / 10_000):
                status, sell, progress = "목표 도달", True, (f"{'직전 공식 종가' if daily else '장중 현재가'} {price:,}원 ≥ "
                                                          f"평균 매수가 {avg:,.0f}원 × (1+{tp_bp / 100:g}%)")
        reviews.append({"code": p.code, "thesis_status": status, "catalyst_progress": progress,
                        "remaining_risks": h.counter_scenario if h else "", "sell": sell})
    return {"compared": compared_out, "position_reviews": reviews,
            "cash_only_reason": "" if any(x["action"] == "buy" for x in compared_out)
            else "상승 방향 활성 가설을 가진 적격 후보 없음(규칙 기반)"}


@dataclass
class Candidate:
    code: str
    name: str
    sector: str | None
    official_close: int | None
    official_date: date | None
    trading_value: int | None
    flow_today: bool
    catalyst_ok: bool
    managed: bool
    thesis_id: str | None
    unmet: list[str] = field(default_factory=list)


def gather_candidates(db: Session, today: date, cfg: dict, require_flow: bool = True) -> list[Candidate]:
    """require_flow=False: 수급 공급자(KIS)가 없을 때. 수급은 필수 조건에서 빠지고 '수급 미확인'으로만 남는다
    (가설 점수의 수급 축은 가설 발행 때 근거로 매긴 값 그대로)."""
    from app.services.alerts import blocking_alerts
    codes: dict[str, str | None] = {}
    for h in db.scalars(select(Hypothesis).where(Hypothesis.status.in_(["활성", "중기추적"]))):
        codes.setdefault(h.code, h.uid)
    for rv in db.scalars(select(ResearchVersion).where(ResearchVersion.is_current_candidate)):
        codes.setdefault(rv.code, None)
    out = []
    for code, thesis_id in codes.items():
        inst = db.get(Instrument, code)
        if inst is None:
            continue
        price = latest_official_on_or_before(db, code, today - timedelta(days=1))
        # 당일 수급: KRX 정규장 확정치 또는 KIS 가집계(잠정). 전일 자료로 대체하지 않는다.
        flow = db.scalar(select(InvestorFlow).where(InvestorFlow.code == code, InvestorFlow.trading_date == today,
                                                    InvestorFlow.scope.in_(FLOW_SCOPES)).limit(1)) is not None
        catalyst_ok = False
        if thesis_id:
            h = db.scalar(select(Hypothesis).where(Hypothesis.uid == thesis_id))
            srcs = [s for s in load_sources(db, h.source_ids) if s.checked_at.date() >= today - timedelta(days=14)]
            catalyst_ok = independent_ac_count(srcs) >= 1
        c = Candidate(code, inst.name, inst.sector, price.close if price else None, price.trading_date if price else None,
                      price.trading_value if price else None, flow, catalyst_ok, inst.managed_issue, thesis_id)
        if c.official_close is None:
            c.unmet.append("신뢰 가능한 KRX 공식 가격 없음")
        if not c.trading_value or c.trading_value < cfg["min_trading_value_krw"]:
            c.unmet.append(f"거래대금(유동성) 기준 미달 또는 미확인(기준 {cfg['min_trading_value_krw']:,}원)")
        if not flow and require_flow:
            c.unmet.append("당일 종목별 수급(KRX 정규장 범위) 미확인")
        for a in blocking_alerts(db, code, today):
            c.unmet.append(f"최근 {a.severity} 경고: {a.title[:60]}")
        if not catalyst_ok:
            c.unmet.append("최근 14일 내 신규 A~C 촉매 근거 없음")
        if not c.sector:
            c.unmet.append("업종 미확인(업종 분산 확인 불가)")
        if c.managed:
            c.unmet.append("관리종목·거래정지 위험")
        if inst.is_etf:
            c.unmet.append("ETF 판단 경로 미구현")
        out.append(c)
    return out


class Engine:
    def __init__(self, db: Session, ai: GeminiProvider | None = None, quote=None, clock: Clock | None = None,  # noqa: ANN001
                 poll_interval: float = 5.0):
        self.db = db
        self.ai = ai or GeminiProvider()
        if quote is None:
            from app.providers.flows import get_quote_provider
            quote = get_quote_provider()
        self.quote = quote
        self.clock = clock or Clock()
        self.mode = "intraday" if self._quote_usable() else "daily"
        self.poll_interval = poll_interval

    def _quote_usable(self) -> bool:
        if not getattr(self.quote, "enabled", True):
            return False
        if getattr(self.quote, "name", "naver") == "naver":
            return bool(get_setting(self.db, "naver_validation").get("confirmed_by_owner"))
        return True

    def _ops_error(self, exp: Experiment, day: date, reason: str, detail: dict | None = None) -> dict:
        key = f"ops:{exp.id}:{day.isoformat()}:{reason[:60]}"
        try:
            append_event(self.db, exp, "ops_error", {"reason": reason, **(detail or {})}, self.clock.now(),
                         actor=ACTOR, idempotency_key=key)
        except PaperViolation:
            pass  # 같은 날 같은 사유는 한 번만 기록
        return {"result": "ops_error", "reason": reason}

    def run_cycle(self, exp: Experiment) -> dict:
        db = self.db
        now = self.clock.now()
        now_kst = to_kst(now)
        today = now_kst.date()
        if exp.execution_owner != ACTOR:
            return {"result": "skipped", "reason": "이 실험의 실행 권한이 엔진에 없음"}
        if exp.status not in ("첫판단대기", "운용중"):
            return {"result": "skipped", "reason": f"상태 {exp.status}"}
        if not is_in_regular_session(db, now_kst):
            return {"result": "skipped", "reason": "KRX 정규장 시간이 아님(또는 캘린더 미확인)"}
        if exp.end_date and today > exp.end_date:
            return {"result": "skipped", "reason": "운용기간 종료 — 정산 작업 대상"}

        cfg = {**get_setting(db, "paper_defaults"), "min_trading_value_krw": 1_000_000_000}
        daily = self.mode == "daily"
        if daily:
            fills = fill_close_orders(db, exp, now, cfg, actor=ACTOR)  # 지난 종가 주문 정리(아침 작업이 못 했을 때)
            if any(f["result"] == "waiting" and f["trade_date"] != today.isoformat() for f in fills):
                return {"result": "skipped", "reason": "이전 거래일 종가 체결 대기 중(KRX 공식 종가 미발표) — 이중 주문 방지"}
            if self._decided_today(exp, today):
                return self._alert_only(exp, today, now, cfg)
            if exp.end_date and today >= exp.end_date:
                return {"result": "skipped", "reason": "운용 종료일 — 종가 체결 주문을 내지 않음(정산은 종료일 공식 종가)"}

        st = replay(db, exp)
        from app.providers.flows import get_flow_provider
        require_flow = not daily or getattr(get_flow_provider(), "name", "") != "flows-unconfigured"
        candidates = gather_candidates(db, today, cfg, require_flow=require_flow)
        eligible = [c for c in candidates if not c.unmet]
        # 서로 다른 업종에서 최대 3개
        seen_sectors, compared = set(), []
        for c in eligible:
            if c.sector not in seen_sectors:
                compared.append(c)
                seen_sectors.add(c.sector)
            if len(compared) == 3:
                break
        if not compared and not st.held:
            return self._ops_error(exp, today, "필수 데이터를 모두 갖춘 후보가 없음",
                                   {"exclusions": [{"code": c.code, "unmet": c.unmet} for c in candidates]})

        prices = {c.code: c.official_close for c in candidates if c.official_close}
        for p in st.held:
            row = paper_close_on_or_before(db, p.code, today - timedelta(days=1))
            if row:
                prices[p.code] = row.close
        material = {
            "trading_date": today.isoformat(),
            "candidates": [{"code": c.code, "name": c.name, "sector": c.sector, "last_official_close": c.official_close,
                            "official_date": str(c.official_date), "trading_value_krw": c.trading_value,
                            "thesis_id": c.thesis_id} for c in compared],
            "positions": [{"code": p.code, "thesis_id": p.thesis_id, "invalidation_price": p.invalidation_price}
                          for p in st.held],
        }
        if not self.ai.configured:
            # AI 판단기가 없으면 규칙 기반: Claude 조사로 발행된 활성 가설 + 위험 규칙으로 결정한다.
            self.decider_name = RULES_ID
            data = rule_decide(db, compared, st, prices, cfg, self.quote, now, daily=daily)
            return self._apply(exp, today, now, data, compared, candidates, st, prices, cfg)
        self.decider_name = self.ai.model
        res = self.ai.generate_json(
            "후보를 촉매·실제 개선·수급·상대강도·거시 적합성 각 0~2점으로 비교하고, 매수 제안 시 사실 기반 무효화 "
            "조건과 가격, 이벤트 위험, 비용 후 보상 시나리오를 제시하라. 보유 포지션은 가설 상태를 점검하라. "
            "막연한 시장 불확실성만으로 현금 100%를 택하지 말고, 그렇게 할 경우 후보별 미달 요건을 적어라.",
            material, AI_SCHEMA)
        if not res.ok:
            return self._ops_error(exp, today, f"AI 판단기 호출 실패: {res.status.value}", {"detail": res.detail})
        return self._apply(exp, today, now, res.data, compared, candidates, st, prices, cfg)

    def _decided_today(self, exp: Experiment, today: date) -> bool:
        return any(ev.payload.get("trading_date") == today.isoformat() and ev.payload.get("kind", "full") == "full"
                   for ev in events(self.db, exp.id, "decision"))

    def _entry_times(self, exp: Experiment) -> dict:
        """종목별 가장 최근 매수 주문의 판단 시각(위험 경고는 이 시각 이후 잡힌 것만 매도 근거로 쓴다)."""
        from datetime import datetime as _dt
        out = {}
        for ev in events(self.db, exp.id, "order"):
            if ev.payload.get("side") == "buy":
                out[ev.payload["code"]] = _dt.fromisoformat(ev.payload["decisionAt"])
        return out

    def _alert_sells(self, exp: Experiment, st) -> list[dict]:  # noqa: ANN001
        from app.services.alerts import danger_since
        entry = self._entry_times(exp)
        selling = {o["code"] for o in st.open_orders.values() if o.get("side") == "sell"}
        out = []
        for p in st.held:
            if p.code in selling:
                continue
            hits = danger_since(self.db, p.code, entry.get(p.code))
            if hits:
                out.append({"code": p.code, "quantity": p.quantity, "thesis_id": p.thesis_id,
                            "alert_ids": [a.id for a in hits], "reason": f"위험 경고: {hits[-1].title[:80]}"})
        return out

    def _alert_only(self, exp: Experiment, today: date, now, cfg: dict) -> dict:  # noqa: ANN001
        """daily 모드에서 그날 판단을 이미 했으면, 새 위험 경고가 잡힌 보유 종목의 매도만 낸다."""
        st = replay(self.db, exp)
        if not self._alert_sells(exp, st):
            return {"result": "skipped", "reason": "오늘 판단 완료, 보유 종목에 새 위험 경고 없음"}
        self.decider_name = "alert-rules-v1"
        return self._apply(exp, today, now, {"compared": [], "position_reviews": [], "kind": "alert"}, [], [], st,
                           {}, cfg)

    def _apply(self, exp, today, now, data, compared, candidates, st, prices, cfg) -> dict:  # noqa: ANN001, PLR0913
        db = self.db
        daily = self.mode == "daily"
        by_code = {c.code: c for c in compared}
        decision_id = f"D-{exp.id}-{uuid.uuid4().hex[:10]}"
        buys, rejected = [], []
        for prop in (data.get("compared") or [])[:3]:
            code = str(prop.get("code", ""))
            c = by_code.get(code)
            if c is None:
                rejected.append({"code": code, "reason": "비교 대상 후보가 아님"})
                continue
            scores = prop.get("scores") or {}
            if any(not isinstance(scores.get(a), int) or scores.get(a) not in (0, 1, 2) for a in AXES):
                rejected.append({"code": code, "reason": "점수 형식 오류"})
                continue
            total = sum(scores[a] for a in AXES)
            if prop.get("action") != "buy":
                continue
            reasons = []
            if total < 6:
                reasons.append(f"점수 {total}점(<6)")
            for f, label in (("catalyst", "촉매"), ("invalidation_condition", "무효화 조건"), ("event_risk", "이벤트 위험"),
                             ("next_check", "다음 확인"), ("counter_scenario", "반대 시나리오")):
                if not str(prop.get(f, "")).strip():
                    reasons.append(f"{label} 누락")
            inval = prop.get("invalidation_price")
            if not isinstance(inval, int) or inval <= 0 or inval >= c.official_close:
                reasons.append("무효화 가격이 올바르지 않음")
            if not isinstance(prop.get("reward_scenario_pct"), (int, float)):
                reasons.append("비용 후 보상 시나리오 누락")
            add_on = bool(prop.get("add_on")) and code in {p.code for p in st.held}
            exploration = total < 7 and not add_on  # 추가매수는 탐색 비중 범위를 적용하지 않음
            if reasons:
                rejected.append({"code": code, "reason": "; ".join(reasons)})
                continue
            target = prop.get("target_weight_bp") or 0
            if exploration:
                target = min(max(target, cfg["exploration_min_bp"]), cfg["exploration_max_bp"])
            target = min(target, exp.max_position_bp)
            # 종가 체결(daily)은 체결 가격이 판단 때 본 직전 종가보다 오를 수 있다. 비중·현금이 꽉 차게 사면
            # 조금만 올라도 체결 때 재검증에서 취소되므로, 그만큼 높은 가격을 가정해 수량을 잡는다.
            size_price = c.official_close
            if daily:
                size_price = c.official_close * (10_000 + int(cfg.get("close_fill_buffer_bp", 500))) // 10_000
            qty = risk.size_buy(exp, st, size_price, inval, target, prices, cfg)
            if qty <= 0:
                rejected.append({"code": code, "reason": "비중·손실설계(NAV 1%)·현금 조건을 만족하는 정수 수량 없음"})
                continue
            plan_check = risk.check_buy(exp, st, risk.BuyPlan(code, qty, c.official_close, inval, c.sector, exploration),
                                        prices, cfg)
            if plan_check:
                rejected.append({"code": code, "reason": "; ".join(plan_check)})
                continue
            buys.append({"code": code, "quantity": qty, "invalidation_price": inval, "sector": c.sector,
                         "exploration": exploration, "thesis_id": c.thesis_id, "score": total, "scores": scores,
                         "catalyst": prop["catalyst"], "not_priced_reason": prop.get("not_priced_reason", ""),
                         "counter_scenario": prop["counter_scenario"],
                         "invalidation_condition": prop["invalidation_condition"], "event_risk": prop["event_risk"],
                         "next_check": prop["next_check"], "reward_scenario_pct": prop["reward_scenario_pct"]})
            if len(buys) + len(st.held) >= exp.max_positions:
                break
        reviews = []
        sells = []
        held_codes = {p.code: p for p in st.held}
        for r in data.get("position_reviews") or []:
            if r.get("code") in held_codes:
                reviews.append({k: r.get(k) for k in ("code", "thesis_status", "catalyst_progress", "remaining_risks")})
                if r.get("sell") and r.get("thesis_status") in ("무효화", "목표 도달"):
                    sells.append({"code": r["code"], "quantity": held_codes[r["code"]].quantity,
                                  "thesis_id": held_codes[r["code"]].thesis_id})
        open_sell = {o["code"] for o in st.open_orders.values() if o.get("side") == "sell"}
        sells = [x for x in sells if x["code"] not in open_sell]
        for a in self._alert_sells(exp, st):
            if a["code"] not in {x["code"] for x in sells}:
                sells.append(a)
                reviews.append({"code": a["code"], "thesis_status": "무효화", "catalyst_progress": a["reason"],
                                "remaining_risks": ""})
        cash_reason = str(data.get("cash_only_reason", "")).strip()
        if compared and not buys and not st.held and not cash_reason:
            cash_reason = "AI가 현금 유지 사유를 제시하지 않음 — 후보별 미달 요건은 rejected 참조"

        decision_at = self.clock.now()
        try:
            lock_on_first_decision(db, exp, today, ACTOR)
        except LifecycleError as e:
            return self._ops_error(exp, today, str(e))
        append_event(db, exp, "decision", {
            "decision_id": decision_id, "decisionAt": decision_at.isoformat(), "trading_date": today.isoformat(),
            "compared": [c.code for c in compared], "buys": buys, "sells": sells, "rejected": rejected,
            "exclusions": [{"code": c.code, "unmet": c.unmet} for c in candidates if c.unmet],
            "position_reviews": reviews, "cash_only_reason": cash_reason if not buys else None,
            "ai_model": getattr(self, "decider_name", self.ai.model), "mode": self.mode,
            "kind": data.get("kind", "full"), **(CLOSE_POLICY if daily else POLICY)}, decision_at, actor=ACTOR,
            idempotency_key=f"decision:{decision_id}")
        if reviews:
            append_event(db, exp, "position_review", {"decision_id": decision_id, "reviews": reviews}, decision_at,
                         actor=ACTOR)
        results = []
        for side, items in (("sell", sells), ("buy", buys)):
            for it in items:
                order_id = f"O-{uuid.uuid4().hex[:12]}"
                order = {"order_id": order_id, "decision_id": decision_id, "thesis_id": it.get("thesis_id"),
                         "code": it["code"], "side": side, "quantity": it["quantity"],
                         "invalidation_price": it.get("invalidation_price"), "sector": it.get("sector"),
                         "exploration": it.get("exploration", False), "decisionAt": decision_at.isoformat(),
                         "createdAt": decision_at.isoformat(), **({"reason": it["reason"], "alert_ids": it["alert_ids"]}
                                                                  if it.get("alert_ids") else {})}
                if daily:
                    order.update({"trade_date": today.isoformat(), "executionAt": f"{today.isoformat()} KRX 공식 종가",
                                  **CLOSE_POLICY})
                else:
                    order.update({"executionAt": decision_at.isoformat(), **POLICY})
                append_event(db, exp, "order", order, decision_at, actor=ACTOR, idempotency_key=f"order:{order_id}")
                if daily:
                    results.append({"order_id": order_id, "code": it["code"], "side": side,
                                    "result": "pending_close"})
                    continue
                r = execute_immediate(db, exp, order, self.quote.fetch, prices, cfg, actor=ACTOR, clock=self.clock,
                                      poll_interval=self.poll_interval)
                results.append({"order_id": order_id, "code": it["code"], "side": side, "result": r["result"]})
        return {"result": "decided", "decision_id": decision_id, "orders": results, "rejected": rejected}
