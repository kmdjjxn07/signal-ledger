"""
주간 성적표: 한 주(월~일)의 모의투자 성과와 가설 검증 결과를 따로 정리해 한 번만 기록한다(append-only).

언제 만드나
- KRX 공식 종가는 다음 거래일 아침에야 발표된다. 그래서 금요일 종가까지 반영한 성적표는
  다음 주 첫 거래일의 개장 전 작업(금요일 종가 체결·가설 판정)이 끝난 뒤에 만든다.
- 조건: (1) 그 주 캘린더가 확인됨 (2) 그 주 마지막 거래일의 KRX 공식 지수 종가가 있음
  (3) 오늘 개장 전 작업이 성공함 (4) 그 주 거래일 종가로 체결될 주문이 남아 있지 않음.
  조건이 안 되면 만들지 않고 다음 실행에서 다시 본다(추측으로 채우지 않음).
- 거래일이 하나도 없는 주는 만들지 않는다.

무엇을 담나
- 모의투자: 실험별 주간 수익률·누적 수익률(비용 후, KRX 공식 종가 평가), 같은 기간 기준지수, 현금 비중, 보유 비중,
  체결·비용. 최종 성적은 운용 종료일 수익률이므로 진행 중 실험은 '중간 성적'으로 표시한다.
- 가설 검증: 이번 주 판정(적중·빗나감·보합·보류), 새로 발행·무효화된 가설, AI 조사 결과, 누적 적중률.
- 개별 종목 종가는 적지 않는다(비율·모의 원장 금액만).
"""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import (
    AuditLog, Experiment, Hypothesis, HypothesisEvaluation, Instrument, JobRun, ResearchVersion, WeeklyReport,
)
from app.money import pct_change
from app.paper.ledger import _event_day, events, replay
from app.services.calendar import CalendarUnknown, previous_trading_day, trading_days_between
from app.services.market_data import latest_official, paper_close
from app.timeutil import KST, to_kst, utcnow

ACTOR = "job:weekly_report"
INDEXES = (("IDX:KOSPI", "코스피"), ("IDX:KOSDAQ", "코스닥"))
OUTCOME_KO = {"hit": "적중", "miss": "빗나감", "flat": "보합", "pending": "판정 보류"}
STATUS_KO = {"등록": "등록만 됨", "첫판단대기": "첫 판단 전", "운용중": "운용 중", "정산대기": "정산 대기",
             "검증완료": "검증 완료", "폐기": "폐기"}
BASIS = ("평가는 KRX 정규장 공식 종가, 거래비용(수수료·매도세) 차감 후. 세금·배당 미반영. 모의 기록이며 실제 주문이 아닙니다. "
         "진행 중인 실험의 최종 성적은 운용 종료일 종가 기준 수익률입니다.")


def week_id(monday: date) -> str:
    y, w, _ = monday.isocalendar()
    return f"{y}-W{w:02d}"


def monday_of(d: date) -> date:
    return d - timedelta(days=d.weekday())


def label(content: dict) -> str:
    """사람이 읽는 주 이름. 예: '2026년 12월 14일~18일 주간'."""
    p = content["period"]
    a, b = date.fromisoformat(p["first_trading_day"]), date.fromisoformat(p["last_trading_day"])
    tail = f"{b.day}일" if a.month == b.month else f"{b.month}월 {b.day}일"
    return f"{a.year}년 {a.month}월 {a.day}일~{tail} 주간"


def _s(v: Decimal | None) -> str | None:
    return None if v is None else str(v)


def _name(db: Session, code: str) -> str:
    inst = db.get(Instrument, code)
    return inst.name if inst else code


def _index_change(db: Session, code: str, base_day: date | None, day: date) -> str | None:
    if base_day is None:
        return None
    a, b = latest_official(db, code, base_day), latest_official(db, code, day)
    if a is None or b is None or a.scale != b.scale or a.close <= 0:
        return None
    return str(pct_change(b.close, a.close))


def _nav(db: Session, exp: Experiment, day: date) -> tuple[int | None, list[str], object]:
    """그 거래일 종가 기준 NAV. 보유 종목 중 그날 공식 종가가 없는 것이 있으면 None(다른 날 값으로 채우지 않음)."""
    st = replay(db, exp, until=day)
    prices, missing = {}, []
    for p in st.held:
        row = paper_close(db, p.code, day)
        if row is None:
            missing.append(p.code)
        else:
            prices[p.code] = row.close
    return (None if missing else st.nav(prices)), missing, (st, prices)


def _experiment(db: Session, exp: Experiment, first: date, last: date, prev: date | None) -> dict:
    as_of = min(last, exp.end_date) if exp.end_date else last
    nav_end, missing, (st, prices) = _nav(db, exp, as_of)
    if prev is not None and exp.start_date and exp.start_date <= prev:
        nav_start, miss_start, _ = _nav(db, exp, prev)
        missing += [c for c in miss_start if c not in missing]
    else:
        nav_start = exp.initial_capital  # 이번 주에 시작한 실험: 시작 자본에서 출발
    start_base = previous_trading_day(db, exp.start_date) if exp.start_date else None
    week_base = prev if (exp.start_date and prev and exp.start_date <= prev) else start_base
    holdings = []
    if nav_end:
        for p in sorted(st.held, key=lambda x: -(x.quantity * prices.get(x.code, 0))):
            holdings.append({"code": p.code, "name": _name(db, p.code),
                             "weight_pct": str((Decimal(p.quantity * prices[p.code]) * 100 / nav_end)
                                               .quantize(Decimal("0.1")))})
    fills = [e for e in events(db, exp.id, "fill") if first <= _event_day(e) <= as_of]
    decisions = [e for e in events(db, exp.id, "decision") if first <= _event_day(e) <= as_of]
    last_view = None
    if decisions:
        last_view = (decisions[-1].payload.get("market_view") or "")[:600] or None
    settle = next((e.payload for e in events(db, exp.id, "settlement")
                   if exp.end_date and first <= exp.end_date <= last), None)
    days_left = None
    if exp.end_date and exp.end_date > last:
        try:
            days_left = len(trading_days_between(db, last + timedelta(days=1), exp.end_date))
        except CalendarUnknown:
            days_left = None
    return {
        "id": exp.id, "name": exp.name, "status": exp.status, "status_ko": STATUS_KO.get(exp.status, exp.status),
        "executor": "Claude 직접 운용" if exp.execution_owner == "claude" else "가설 규칙 엔진",
        "start_date": exp.start_date.isoformat() if exp.start_date else None,
        "end_date": exp.end_date.isoformat() if exp.end_date else None,
        "as_of": as_of.isoformat(), "initial_capital": exp.initial_capital,
        "nav_start": nav_start, "nav_end": nav_end, "unpriced": missing,
        "week_return_pct": _s(pct_change(nav_end, nav_start)) if nav_end and nav_start else None,
        "total_return_pct": _s(pct_change(nav_end, exp.initial_capital)) if nav_end else None,
        "benchmark": exp.benchmark, "benchmark_name": dict(INDEXES).get(exp.benchmark, exp.benchmark),
        "benchmark_week_pct": _index_change(db, exp.benchmark, week_base, as_of),
        "benchmark_total_pct": _index_change(db, exp.benchmark, start_base, as_of),
        "cash_pct": str((Decimal(st.cash) * 100 / nav_end).quantize(Decimal("0.1"))) if nav_end else None,
        "holdings": holdings, "fills_week": len(fills), "cost_week": sum(e.payload.get("cost", 0) for e in fills),
        "decisions_week": len(decisions), "last_view": last_view,
        "settled_return_pct": settle.get("return_after_cost_pct") if settle else None,
        "trading_days_left": days_left,
    }


def _utc_naive(d: date) -> datetime:
    """KST 그날 0시를 DB 저장 형식(UTC, 시간대 없음)으로."""
    return datetime.combine(d, datetime.min.time(), tzinfo=KST).astimezone(timezone.utc).replace(tzinfo=None)


def _hypotheses(db: Session, first: date, last: date, sunday: date) -> dict:
    from app.services.evaluation import current_event, statistics
    judged = []
    rows = db.scalars(select(HypothesisEvaluation).where(HypothesisEvaluation.judgement_date >= first,
                                                         HypothesisEvaluation.judgement_date <= sunday)
                      .order_by(HypothesisEvaluation.judgement_date, HypothesisEvaluation.id))
    for ev in rows:
        cur = current_event(db, ev.hypothesis_id, ev.horizon)
        if cur is None or cur.id != ev.id:
            continue  # 정정된 판정은 최신 것만
        h = db.get(Hypothesis, ev.hypothesis_id)
        judged.append({"uid": h.uid, "code": h.code, "name": h.name,
                       "direction": "상승" if h.direction == "up" else "하락",
                       "horizon": "단기" if ev.horizon == "short" else "중기",
                       "judgement_date": ev.judgement_date.isoformat(), "outcome": ev.outcome,
                       "outcome_ko": OUTCOME_KO.get(ev.outcome, ev.outcome), "change_pct": ev.change_pct})
    s_naive = _utc_naive(monday_of(first))
    e_naive = _utc_naive(sunday + timedelta(days=1))
    issued = [{"uid": h.uid, "code": h.code, "name": h.name, "direction": "상승" if h.direction == "up" else "하락",
               "tier": h.quality_tier, "short_date": h.short_date.isoformat(),
               "by": "AI(Claude)" if (h.issued_by or "").startswith("ai:") else "소유자"}
              for h in db.scalars(select(Hypothesis).where(Hypothesis.issued_at >= s_naive, Hypothesis.issued_at < e_naive)
                                  .order_by(Hypothesis.id))]
    invalidated = []
    for a in db.scalars(select(AuditLog).where(AuditLog.action == "hypothesis.invalidate", AuditLog.at >= s_naive,
                                               AuditLog.at < e_naive).order_by(AuditLog.id)):
        h = db.scalar(select(Hypothesis).where(Hypothesis.uid == a.target))
        invalidated.append({"uid": a.target, "name": h.name if h else None,
                            "reason": str((a.detail or {}).get("reason", ""))[:300]})
    rv = list(db.scalars(select(ResearchVersion).where(ResearchVersion.checked_at >= s_naive,
                                                       ResearchVersion.checked_at < e_naive)))
    stats = statistics(db, last)
    cum = {}
    for hz in ("short", "medium"):
        b = stats[hz]["all"]
        cum[hz] = {"hit": b["hit"], "miss": b["miss"], "flat": b["flat"], "pending": b["pending"],
                   "sample": b["sample"], "hit_rate": _s(b["hit_rate"]), "tracking": b["tracking"]}
    active = db.scalars(select(Hypothesis).where(Hypothesis.status.in_(["활성", "중기추적"]))).all()
    return {"judged": judged, "issued": issued, "invalidated": invalidated,
            "research": {"checked": len(rv), "passed": sum(r.status == "통과" for r in rv)},
            "active_count": len(active), "cumulative": cum, "total_issued": stats["total_issued"]}


def build(db: Session, monday: date, now: datetime) -> dict | None:
    """그 주 성적표 내용. 거래일이 없으면 None. 캘린더 미확인이면 CalendarUnknown."""
    sunday = monday + timedelta(days=6)
    tds = trading_days_between(db, monday, sunday)
    if not tds:
        return None
    first, last = tds[0], tds[-1]
    prev = previous_trading_day(db, first)
    exps, others = [], []
    for exp in db.scalars(select(Experiment).order_by(Experiment.id)):
        if exp.start_date and exp.start_date <= last and (exp.end_date is None or exp.end_date >= first):
            exps.append(_experiment(db, exp, first, last, prev))
        elif exp.start_date is None and exp.status != "폐기":
            others.append({"id": exp.id, "name": exp.name, "status_ko": STATUS_KO.get(exp.status, exp.status)})
    return {
        "week_id": week_id(monday),
        "period": {"monday": monday.isoformat(), "sunday": sunday.isoformat(), "first_trading_day": first.isoformat(),
                   "last_trading_day": last.isoformat(), "previous_close_day": prev.isoformat() if prev else None,
                   "trading_days": len(tds)},
        "generated_at": to_kst(now).strftime("%Y-%m-%d %H:%M KST"),
        "basis": BASIS,
        "market": [{"code": c, "name": n, "week_change_pct": _index_change(db, c, prev, last)} for c, n in INDEXES],
        "paper": {"experiments": exps, "not_started": others},
        "hypotheses": _hypotheses(db, first, last, sunday),
    }


def readiness(db: Session, now: datetime) -> tuple[date | None, str]:
    """지난주 성적표를 지금 만들 수 있는지. (그 주 월요일, 사유)."""
    today = to_kst(now).date()
    monday = monday_of(today) - timedelta(days=7)
    if db.scalar(select(WeeklyReport).where(WeeklyReport.week_id == week_id(monday))):
        return None, "이미 있음"
    try:
        tds = trading_days_between(db, monday, monday + timedelta(days=6))
    except CalendarUnknown as e:
        return None, f"캘린더 미확인: {e}"
    if not tds:
        return None, "거래일 없는 주"
    last = tds[-1]
    if latest_official(db, "IDX:KOSPI", last) is None:
        return None, f"{last} KRX 공식 종가 미발표"
    pre = db.scalar(select(JobRun).where(JobRun.job_name == "pre_brief", JobRun.slot_key == today.isoformat()))
    if pre is None or pre.status != "succeeded":
        return None, "오늘 개장 전 작업(종가 체결·판정) 완료 대기"
    for exp in db.scalars(select(Experiment).where(Experiment.status == "운용중")):
        waiting = [o for o in replay(db, exp).open_orders.values()
                   if o.get("trade_date") and date.fromisoformat(o["trade_date"]) <= last]
        if waiting:
            return None, f"실험 #{exp.id}: {last} 이전 종가 체결 대기 주문 있음"
    return monday, "ok"


def maybe_generate(db: Session, now: datetime) -> dict:
    monday, why = readiness(db, now)
    if monday is None:
        return {"result": "waiting" if why not in ("이미 있음", "거래일 없는 주") else "skipped", "reason": why}
    content = build(db, monday, now)
    if content is None:
        return {"result": "skipped", "reason": "거래일 없는 주"}
    db.add(WeeklyReport(week_id=content["week_id"], period_start=monday,
                        last_trading_day=date.fromisoformat(content["period"]["last_trading_day"]),
                        content=content, created_by=ACTOR, created_at=utcnow()))
    db.flush()
    return {"result": "created", "week_id": content["week_id"]}


# ---------------------------------------------------------------- 글(마크다운)

def _pct(v: str | None) -> str:
    if v is None:
        return "—"
    d = Decimal(v)
    return f"{d:+}%" if d else "0.00%"


def _won(v: int | None) -> str:
    return "—" if v is None else f"{v:,}원"


def render_markdown(content: dict) -> str:
    p, hy = content["period"], content["hypotheses"]
    out = [f"# 주간 성적표 · {label(content)}", "",
           f"- 기준일: {p['last_trading_day']} (이번 주 거래일 {p['trading_days']}일, 직전 주 마지막 거래일 "
           f"{p['previous_close_day'] or '—'} 대비)",
           f"- 만든 시각: {content['generated_at']} (한 번 만든 뒤에는 고치지 않습니다)",
           "- " + " · ".join(f"{m['name']} {_pct(m['week_change_pct'])}" for m in content["market"]) + " (주간 지수 변화)",
           "", "## 1. 모의투자 성적 (Claude 투자 실력)", ""]
    exps = content["paper"]["experiments"]
    if not exps:
        out.append("이번 주에 운용한 실험이 없습니다.")
    for e in exps:
        out += [f"### 실험 #{e['id']} {e['name']} — {e['status_ko']} ({e['executor']})", "",
                f"- 운용 기간: {e['start_date'] or '—'} ~ {e['end_date'] or '—'}"
                + (f" (남은 거래일 {e['trading_days_left']}일)" if e["trading_days_left"] is not None else ""),
                f"- 누적 수익률(비용 후): **{_pct(e['total_return_pct'])}** · 같은 기간 {e['benchmark_name']} "
                f"{_pct(e['benchmark_total_pct'])}",
                f"- 이번 주 수익률: {_pct(e['week_return_pct'])} · 같은 기간 {e['benchmark_name']} {_pct(e['benchmark_week_pct'])}",
                f"- 자산: {_won(e['nav_start'])} → {_won(e['nav_end'])} (시작 자본 {_won(e['initial_capital'])}) · "
                f"현금 비중 {e['cash_pct'] + '%' if e['cash_pct'] else '—'}",
                f"- 이번 주 판단 {e['decisions_week']}회 · 체결 {e['fills_week']}건 · 거래비용 {_won(e['cost_week'])}"]
        if e["settled_return_pct"] is not None:
            out.append(f"- 🏁 이번 주 정산 완료: 최종 수익률 **{_pct(e['settled_return_pct'])}** (종료일 공식 종가)")
        elif e["status"] == "운용중":
            out.append("- 아직 운용 중이라 중간 성적입니다. 최종 성적은 종료일 종가 기준 수익률입니다.")
        if e["unpriced"]:
            out.append(f"- ⚠ 공식 종가가 없는 보유 종목이 있어 평가하지 못했습니다: {', '.join(e['unpriced'])}")
        if e["holdings"]:
            out.append("- 보유 비중: " + ", ".join(f"{h['name']}({h['code']}) {h['weight_pct']}%" for h in e["holdings"]))
        if e["last_view"]:
            out.append(f"- 마지막 시장 판단: {e['last_view']}")
        out.append("")
    if content["paper"]["not_started"]:
        out.append("아직 시작하지 않은 실험: " + ", ".join(
            f"#{x['id']} {x['name']}({x['status_ko']})" for x in content["paper"]["not_started"]))
        out.append("")
    out += ["## 2. 가설 검증 결과 (모의투자와 별개)", ""]
    if hy["judged"]:
        out += ["| 가설 | 종목 | 방향 | 구간 | 판정일 | 결과 | 변화율 |", "|---|---|---|---|---|---|---|"]
        for j in hy["judged"]:
            out.append(f"| {j['uid']} | {j['name']}({j['code']}) | {j['direction']} | {j['horizon']} | "
                       f"{j['judgement_date']} | {j['outcome_ko']} | {_pct(j['change_pct'])} |")
    else:
        out.append("이번 주에 판정일이 된 가설이 없습니다.")
    out.append("")
    out.append(f"- 새로 발행한 가설 {len(hy['issued'])}건" + (": " + ", ".join(
        f"{h['name']}({h['code']}) {h['direction']} · {h['by']}" for h in hy["issued"]) if hy["issued"] else ""))
    if hy["invalidated"]:
        out.append("- 무효화: " + ", ".join(f"{x['uid']} {x['name'] or ''} — {x['reason']}" for x in hy["invalidated"]))
    out.append(f"- AI 조사 {hy['research']['checked']}건 중 통과 {hy['research']['passed']}건 · 진행 중인 가설 {hy['active_count']}건")
    for hz, name in (("short", "단기"), ("medium", "중기")):
        c = hy["cumulative"][hz]
        rate = f"{c['hit_rate']}%" if c["hit_rate"] is not None else "—"
        note = " (표본 20건 미만: 추적 중)" if c["tracking"] else ""
        out.append(f"- 누적 {name}: 적중률 {rate} · 적중 {c['hit']} · 빗나감 {c['miss']} · 보합 {c['flat']} · "
                   f"보류 {c['pending']}{note}")
    out += ["", "---", content["basis"], ""]
    return "\n".join(out)


def write_markdown(db: Session, out_dir: Path) -> list[str]:
    """아직 파일이 없는 주간 성적표만 state/reports/weekly/<주>.md로 쓴다(있는 파일은 덮어쓰지 않음)."""
    written = []
    for r in db.scalars(select(WeeklyReport).order_by(WeeklyReport.id)):
        path = out_dir / f"{r.week_id}.md"
        if path.exists():
            continue
        out_dir.mkdir(parents=True, exist_ok=True)
        path.write_text(render_markdown(r.content), encoding="utf-8", newline="\n")
        written.append(path.name)
    return written
