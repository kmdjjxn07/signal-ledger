"""
알림: 지난 실행 이후 새로 생긴 중요한 일을 모아 _notify.md로 쓴다. GitHub Actions가 이 파일을 저장소 이슈
("시그널 원장 알림 YYYY-MM-DD")에 올리면, GitHub가 저장소 주인에게 메일·GitHub 앱 알림을 보낸다.

- 알림 대상: 주간 성적표 발행, 위험·주의 경고, 모의투자 주문·체결·만료·취소·운영 오류·정산, 가설 발행·판정, 실패한 예약 작업, 거부된 제출 파일
- 어디까지 알렸는지는 settings 'notify_cursor'에 둔다(공개 상태에 저장됨: 번호만 있음).
- 처음 켜질 때는 과거 기록을 한꺼번에 보내지 않고 현재 위치부터 시작한다.
- 공개 이슈에 올라가므로 공개 원장에 이미 있는 내용만 쓴다(보유종목·키 없음).
"""
from __future__ import annotations

import os
from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import (
    Alert, Experiment, Hypothesis, HypothesisEvaluation, Instrument, JobRun, PaperEvent, WeeklyReport,
)
from app.services.settings_store import get_setting, put_setting
from app.timeutil import to_kst

CURSOR_KEY = "notify_cursor"
OUTCOME = {"hit": "적중", "miss": "빗나감", "flat": "보합"}


def site_url() -> str:
    repo = os.environ.get("GITHUB_REPOSITORY", "")
    if "/" in repo:
        owner, name = repo.split("/", 1)
        return f"https://{owner.lower()}.github.io/{name}/"
    return ""


def _max_id(db: Session, model) -> int:  # noqa: ANN001
    return db.scalar(select(func.max(model.id))) or 0


def _name(db: Session, code: str) -> str:
    inst = db.get(Instrument, code)
    return f"{inst.name}({code})" if inst else code


def _paper_line(db: Session, ev: PaperEvent, base: str) -> str | None:
    p, exp = ev.payload, db.get(Experiment, ev.experiment_id)
    link = f" — [실험 #{exp.id}]({base}paper/{exp.id}/)" if base else f" — 실험 #{exp.id}"
    side = "매수" if p.get("side") == "buy" else "매도"
    if ev.type == "order":
        how = f"{p.get('trade_date')} 종가 체결 예정" if p.get("executionPolicy") == "official-close-v1" else "즉시 체결 시도"
        why = f" · {p['reason']}" if p.get("reason") else ""
        # Claude 직접 운용 매수 주문은 수량 대신 금액(amount_krw)으로 들어온다(체결 때 1주 단위로 수량 결정).
        size = f"{p['quantity']:,}주" if p.get("quantity") is not None else f"{p.get('amount_krw', 0):,}원어치"
        return f"- 📝 주문: {side} {_name(db, p['code'])} {size} ({how}){why}{link}"
    if ev.type == "fill":
        return f"- ✅ 체결: {side} {_name(db, p['code'])} {p['quantity']:,}주 @ {p['fill_price']:,}원{link}"
    if ev.type in ("expiry", "cancel"):
        return f"- ⏹ 주문 {'만료' if ev.type == 'expiry' else '취소'}: {p.get('reason', '')}{link}"
    if ev.type == "ops_error":
        return f"- ⚙ 모의투자 운영 오류: {p.get('reason', '')}{link}"
    if ev.type == "settlement":
        return f"- 🏁 정산 완료: 비용 후 수익률 {p.get('return_after_cost_pct')}%{link}"
    if ev.type == "lifecycle" and p.get("status") in ("운용중", "정산대기", "폐기"):
        return f"- 🔄 실험 상태: {p['status']}{link}"
    return None


def collect(db: Session, inbox_results: list[dict] | None = None, now: datetime | None = None) -> list[str]:
    cur = get_setting(db, CURSOR_KEY)
    latest = {"alert": _max_id(db, Alert), "paper": _max_id(db, PaperEvent), "hyp": _max_id(db, Hypothesis),
              "eval": _max_id(db, HypothesisEvaluation), "job": _max_id(db, JobRun),
              "weekly": _max_id(db, WeeklyReport)}
    if not cur.get("initialized"):
        put_setting(db, CURSOR_KEY, {**latest, "initialized": True})
        return []
    base = site_url()
    lines: list[str] = []
    for a in db.scalars(select(Alert).where(Alert.id > cur.get("alert", 0)).order_by(Alert.id)):
        src = {"dart": "DART 공시", "ai_news": "AI 뉴스 점검"}.get(a.kind, "소유자")
        icon = "🚨" if a.severity == "위험" else "⚠️"
        lines.append(f"- {icon} {a.severity} 경고 — {_name(db, a.code)}: [{a.title}]({a.url}) ({src})")
    for ev in db.scalars(select(PaperEvent).where(PaperEvent.id > cur.get("paper", 0)).order_by(PaperEvent.id)):
        try:
            line = _paper_line(db, ev, base)
        except (KeyError, TypeError, ValueError):  # 사건 하나 때문에 알림 전체가 멈추지 않게
            line = f"- ⚙ 모의투자 사건 #{ev.id}({ev.type}) — 알림 문구를 만들지 못했어요(원장 기록은 정상)"
        if line:
            lines.append(line)
    for h in db.scalars(select(Hypothesis).where(Hypothesis.id > cur.get("hyp", 0)).order_by(Hypothesis.id)):
        who = "AI" if (h.issued_by or "").startswith("ai:") else "소유자"
        lines.append(f"- 💡 가설 발행({who}): {_name(db, h.code)} {'상승' if h.direction == 'up' else '하락'} · 촉매: {h.catalyst}")
    for e in db.scalars(select(HypothesisEvaluation).where(HypothesisEvaluation.id > cur.get("eval", 0))
                        .order_by(HypothesisEvaluation.id)):
        if e.outcome in OUTCOME:
            h = db.get(Hypothesis, e.hypothesis_id)
            lines.append(f"- 📊 가설 판정: {_name(db, h.code)} {'단기' if e.horizon == 'short' else '중기'} "
                         f"{OUTCOME[e.outcome]} ({e.change_pct}%)")
    for j in db.scalars(select(JobRun).where(JobRun.id > cur.get("job", 0), JobRun.status == "failed")):
        lines.append(f"- ❌ 예약 작업 실패: {j.job_name} ({j.slot_key})")
    from app.services.weekly_report import label
    for w in db.scalars(select(WeeklyReport).where(WeeklyReport.id > cur.get("weekly", 0)).order_by(WeeklyReport.id)):
        link = f" — [보기]({base}reports/{w.week_id}/)" if base else ""
        lines.append(f"- 📅 주간 성적표 발행: {label(w.content)}{link}")
    for r in inbox_results or []:
        if not r.get("ok"):
            lines.append(f"- 📥 제출 파일 거부: {r.get('file')} — {str(r.get('error') or '')[:200]}")
    put_setting(db, CURSOR_KEY, {**latest, "initialized": True})
    return lines


def render(lines: list[str], now: datetime) -> str:
    base = site_url()
    head = f"**{to_kst(now).strftime('%Y-%m-%d %H:%M')} KST 실행**"
    tail = f"\n\n[공개 사이트]({base})" if base else ""
    return head + "\n\n" + "\n".join(lines) + tail + "\n\n<sub>시그널 원장 자동 알림 · 모의 기록이며 투자 권유가 아닙니다.</sub>\n"
