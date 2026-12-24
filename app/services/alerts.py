"""
위험·주의 경고: DART 공시 자동 감시(30분 간격)와 AI 장중 뉴스 점검.

- 위험: 보유 중이면 다음 엔진 판단에서 매도(규칙), 신규 매수 차단.
- 주의: 신규 매수만 차단. 보유 종목을 강제로 팔지 않는다.

공시 제목(report_nm)만으로 분류한다. 본문 해석·숫자 추출은 하지 않는다. 분류 규칙은 위에서부터 처음 맞는 것 하나.
가격을 화면에서 읽어 오지 않는다(체결 근거는 KRX 공식 종가 또는 KIS 관측만).
"""
from __future__ import annotations

import hashlib
from datetime import date, datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import Alert, Instrument
from app.timeutil import to_kst, utcnow

DANGER, CAUTION = "위험", "주의"
SEVERITIES = (DANGER, CAUTION)
BLOCK_DAYS = 5  # 경고 후 이 기간(달력일) 동안 신규 매수 차단

# (포함 문자열, 등급). 공백을 지운 공시 제목에 대해 순서대로 검사.
DART_RULES: tuple[tuple[str, str], ...] = (
    ("정지해제", CAUTION),            # 매매거래정지및정지해제(중요내용공시): 중요 공시 직전의 짧은 정지
    ("상장폐지", DANGER),
    ("관리종목", DANGER),
    ("매매거래정지", DANGER),
    ("회생절차", DANGER),
    ("파산", DANGER),
    ("부도", DANGER),
    ("해산사유", DANGER),
    ("횡령", DANGER),
    ("배임", DANGER),
    ("영업정지", DANGER),
    ("감자결정", DANGER),
    ("유상증자결정", DANGER),
    ("전환사채권발행결정", DANGER),
    ("신주인수권부사채권발행결정", DANGER),
    ("교환사채권발행결정", DANGER),
    ("불성실공시법인", DANGER),
    ("소송등의제기", CAUTION),
    ("소송등의판결", CAUTION),
    ("최대주주변경", CAUTION),
    ("조회공시요구", CAUTION),
    ("풍문또는보도에대한해명", CAUTION),
    ("자기주식처분결정", CAUTION),
    ("투자주의", CAUTION),
    ("투자경고", CAUTION),
    ("투자위험", CAUTION),
    ("단기과열", CAUTION),
)


def classify_report(report_nm: str) -> tuple[str, str] | None:
    """공시 제목 → (등급, 걸린 규칙). 해당 없으면 None."""
    name = "".join((report_nm or "").split())
    for key, sev in DART_RULES:
        if key in name:
            return sev, key
    return None


def _date8(s: str | None) -> date | None:
    try:
        return datetime.strptime(str(s), "%Y%m%d").date()
    except (TypeError, ValueError):
        return None


def add_alert(db: Session, *, code: str, kind: str, severity: str, title: str, url: str, check: str, added_by: str,
              dedupe_key: str, matched: str | None = None, quote: str | None = None,
              published_date: date | None = None) -> tuple[Alert, bool]:
    """(경고, 새로 만들었는지). 같은 dedupe_key는 한 번만 저장한다."""
    existing = db.scalar(select(Alert).where(Alert.dedupe_key == dedupe_key))
    if existing is not None:
        return existing, False
    if severity not in SEVERITIES:
        raise ValueError(f"등급은 {SEVERITIES} 중 하나여야 합니다")
    row = Alert(code=code, kind=kind, severity=severity, title=title[:300], url=url[:1000], check=check,
                added_by=added_by, dedupe_key=dedupe_key, matched=matched, quote=(quote or None) and quote[:400],
                published_date=published_date, detected_at=utcnow())
    nested = db.begin_nested()
    try:
        db.add(row)
        db.flush()
        nested.commit()
    except IntegrityError:
        nested.rollback()
        return db.scalar(select(Alert).where(Alert.dedupe_key == dedupe_key)), False
    return row, True


NET_FAIL_STOP = 2  # 연속 네트워크 오류가 이만큼이면 이번 감시의 나머지 종목은 건너뛴다


def dart_watch(db: Session, codes: list[str], day: date, actor: str = "job:dart_watch", provider=None) -> dict:  # noqa: ANN001
    """감시 종목들의 최근 공시(주말·저녁 공시를 놓치지 않도록 3일 전부터)를 확인해 위험·주의 공시를 경고로 남긴다."""
    from app.providers.dart import DartProvider
    from app.providers.base import PStatus
    from app.services.market_data import log_fetch
    prov = provider or DartProvider()
    if not getattr(prov, "api_key", None):
        return {"result": "skipped", "reason": "DART_API_KEY 없음"}
    out = {"checked": 0, "new_alerts": [], "no_corp_code": [], "errors": {}}
    net_fail = 0
    for code in codes:
        inst = db.get(Instrument, code)
        if inst is None or inst.is_etf or not inst.corp_code:
            out["no_corp_code"].append(code)
            continue
        if net_fail >= NET_FAIL_STOP:
            # DART가 연달아 시간 초과면 나머지를 기다려 봐야 시간만 쓴다(2026-12-22 16:00, 15종목 × 8초 모두 시간 초과).
            # 30분 뒤 다음 감시가 3일 범위로 다시 보므로 놓치는 공시는 없다. 부르지 않았으니 fetch_logs엔 남기지 않는다.
            out.setdefault("skipped_network", []).append(code)
            continue
        res = prov.disclosures(inst.corp_code, day - timedelta(days=3), day)
        log_fetch(db, "dart", f"watch:{code}", res, record_count=len(res.data or []) if res.ok else 0)
        out["checked"] += 1
        net_fail = net_fail + 1 if res.status == PStatus.NETWORK_ERROR else 0
        if res.status == PStatus.EMPTY:
            continue
        if not res.ok:
            out["errors"][code] = res.status.value
            continue
        for it in res.data:
            hit = classify_report(it.get("report_nm", ""))
            if hit is None or not it.get("rcept_no"):
                continue
            sev, key = hit
            _, created = add_alert(db, code=code, kind="dart", severity=sev, title=it["report_nm"], url=it["url"],
                                   check="official", added_by=actor, matched=key,
                                   dedupe_key=f"dart:{it['rcept_no']}:{code}", published_date=_date8(it.get("rcept_dt")))
            if created:
                out["new_alerts"].append({"code": code, "severity": sev, "title": it["report_nm"]})
    return out


def _alert_day(a: Alert) -> date:
    return a.published_date or to_kst(a.detected_at).date()


def blocking_alerts(db: Session, code: str, day: date, days: int = BLOCK_DAYS) -> list[Alert]:
    """신규 매수를 막는 최근 경고(위험·주의)."""
    since = day - timedelta(days=days)
    rows = db.scalars(select(Alert).where(Alert.code == code).order_by(Alert.id))
    return [a for a in rows if since <= _alert_day(a) <= day]


def danger_since(db: Session, code: str, since: datetime | None) -> list[Alert]:
    """since(포지션 진입 판단 시각) 이후 새로 잡힌 '위험' 경고."""
    q = select(Alert).where(Alert.code == code, Alert.severity == DANGER)
    if since is not None:
        if since.tzinfo is not None:
            since = since.astimezone(timezone.utc).replace(tzinfo=None)
        q = q.where(Alert.detected_at > since)
    return list(db.scalars(q.order_by(Alert.id)))


def url_key(url: str) -> str:
    return hashlib.sha256(url.strip().encode()).hexdigest()[:20]
