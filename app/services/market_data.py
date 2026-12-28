"""
공식 가격·관측·공시 매핑 저장.

- 실패 응답은 기존 성공 레코드를 절대 덮어쓰지 않는다(아무것도 쓰지 않고 fetch_logs에만 기록).
- 같은 내용(해시 동일)은 중복 저장하지 않는다.
- 내용이 바뀐 정정값은 새 행으로 저장하고 supersedes_id로 이전 행과 연결한다.
- 거래일인데 빈 응답이면 '미발행', 캘린더상 휴장이면 '휴장', 캘린더 미확인이면 호출하지 않는다.
"""
from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import EtfDailyPrice, EtfResearchVersion, FetchLog, Instrument, Observation, OfficialPrice
from app.providers.base import ProviderResult, PStatus
from app.providers.krx import DailyRow, EtfDailyRow, KrxDailyProvider
from app.providers.naver import validate_quote
from app.services.calendar import day_info
from app.services.settings_store import get_setting
from app.services.sources import canonical_json, sha256_text, store_raw
from app.timeutil import kst_to_utc_naive, utcnow


def log_fetch(db: Session, provider: str, operation: str, res: ProviderResult, record_count: int = 0,
              raw_sha: str | None = None) -> FetchLog:
    row = FetchLog(provider=provider, operation=operation, status=res.status.value, http_status=res.http_status,
                   detail=(res.detail or "")[:1000], raw_sha256=raw_sha, record_count=record_count)
    db.add(row)
    db.flush()
    return row


def latest_official(db: Session, code: str, d: date) -> OfficialPrice | None:
    """(종목, 거래일)의 최신판(정정 반영) 공식 가격."""
    return db.scalar(select(OfficialPrice).where(OfficialPrice.code == code, OfficialPrice.trading_date == d)
                     .order_by(OfficialPrice.id.desc()).limit(1))


def latest_official_on_or_before(db: Session, code: str, d: date) -> OfficialPrice | None:
    last_date = db.scalar(select(func.max(OfficialPrice.trading_date))
                          .where(OfficialPrice.code == code, OfficialPrice.trading_date <= d))
    return latest_official(db, code, last_date) if last_date else None


# ---- 모의투자 체결·평가용 공식 종가 (주식: official_prices, ETF: etf_daily_prices)
# KRX 주식 일별 자료(stk/ksq_bydd_trd)에는 ETF가 없으므로, 종목 마스터가 ETF인데 주식 표에 값이 없으면
# 같은 KRX 공식 API의 ETF 일별 자료(etf_bydd_trd) 종가를 쓴다. 주식 표에 값이 있으면 언제나 그것이 먼저다.

def _is_etf_code(db: Session, code: str) -> bool:
    inst = db.get(Instrument, code)
    return bool(inst is not None and inst.is_etf)


def latest_etf_daily(db: Session, code: str, d: date) -> EtfDailyPrice | None:
    """(ETF, 거래일)의 최신판(정정 반영) 공식 ETF 일별 값."""
    return db.scalar(select(EtfDailyPrice).where(EtfDailyPrice.code == code, EtfDailyPrice.trading_date == d)
                     .order_by(EtfDailyPrice.id.desc()).limit(1))


def paper_close(db: Session, code: str, d: date) -> OfficialPrice | EtfDailyPrice | None:
    """모의투자 체결·평가에 쓰는 그 거래일 KRX 공식 종가 행. 다른 날 값으로 대체하지 않는다."""
    row = latest_official(db, code, d)
    if row is None and _is_etf_code(db, code):
        return latest_etf_daily(db, code, d)
    return row


def paper_close_on_or_before(db: Session, code: str, d: date) -> OfficialPrice | EtfDailyPrice | None:
    row = latest_official_on_or_before(db, code, d)
    if row is None and _is_etf_code(db, code):
        last_date = db.scalar(select(func.max(EtfDailyPrice.trading_date))
                              .where(EtfDailyPrice.code == code, EtfDailyPrice.trading_date <= d))
        return latest_etf_daily(db, code, last_date) if last_date else None
    return row


def price_ref(row: OfficialPrice | EtfDailyPrice) -> dict:
    """체결·취소 기록에 남길 가격 출처 칸. 주식은 예전과 같은 official_price_id, ETF는 etf_daily_price_id."""
    if isinstance(row, EtfDailyPrice):
        return {"etf_daily_price_id": row.id}
    return {"official_price_id": row.id}


def is_full_day_for(db: Session, code: str, d: date) -> bool:
    """그날 이 종목이 들어 있어야 할 공식 자료를 다 받았는지. ETF는 그날 ETF 일별 자료가 하나라도 저장됐는지로 본다
    (검증 판이 있거나 보유 중인 ETF는 저장 대상이라, 그날 자료를 받았는데 없으면 거래정지 등)."""
    if _is_etf_code(db, code) and latest_official_on_or_before(db, code, d) is None:
        return db.scalar(select(EtfDailyPrice.id).where(EtfDailyPrice.trading_date == d).limit(1)) is not None
    return is_full_day(db, d)


def save_official_row(db: Session, row: DailyRow, provider: str, url: str | None) -> tuple[str, OfficialPrice]:
    """반환: ('created' | 'duplicate' | 'corrected', 행)"""
    content_hash = sha256_text(canonical_json(row.raw))
    existing_same = db.scalar(select(OfficialPrice).where(
        OfficialPrice.code == row.code, OfficialPrice.trading_date == row.trading_date,
        OfficialPrice.raw_sha256 == content_hash))
    if existing_same is not None:
        return "duplicate", existing_same
    prev = latest_official(db, row.code, row.trading_date)
    rec = OfficialPrice(code=row.code, trading_date=row.trading_date, close=row.close, open=row.open, high=row.high,
                        low=row.low, volume=row.volume, trading_value=row.trading_value, market_cap=row.market_cap,
                        scale=row.scale, provider=provider, source_url=url, raw_sha256=content_hash,
                        supersedes_id=prev.id if prev else None)
    db.add(rec)
    db.flush()
    return ("corrected" if prev else "created"), rec


# ETF 일별 값은 하루 1,200행 가까이 되므로 전부 쌓지 않는다. 그날 순자산 상위 N개 + 이미 기록 중인 ETF만 저장한다
# (한 번 기록을 시작한 ETF는 괴리율·추적오차 계산이 끊기지 않게 계속 저장). 상위 목록은 저장 범위일 뿐 검증 통과와 무관.
# ETF 검증 판(etf_research_versions)이 한 번이라도 제출된 ETF는 상위 밖이어도 그날부터 저장한다(다음 판의 계산 자료).
ETF_TRACK_TOP_N = 30


def save_etf_daily(db: Session, rows: list[EtfDailyRow], provider: str, url: str | None,
                   top_n: int = ETF_TRACK_TOP_N) -> dict:
    """KRX 공식 ETF 일별 값을 저장한다. 같은 내용은 건너뛰고, 내용이 바뀌면 새 행(supersedes_id)으로 남긴다."""
    tracked = set(db.scalars(select(EtfDailyPrice.code).distinct()))
    tracked |= set(db.scalars(select(EtfResearchVersion.code).distinct()))
    ranked = sorted((r for r in rows if r.net_assets is not None), key=lambda r: (-r.net_assets, r.code))
    keep = tracked | {r.code for r in ranked[:top_n]}
    counts = {"created": 0, "duplicate": 0, "corrected": 0, "skipped": 0}
    for r in rows:
        if r.code not in keep:
            counts["skipped"] += 1
            continue
        content_hash = sha256_text(canonical_json(r.raw))
        same = db.scalar(select(EtfDailyPrice.id).where(EtfDailyPrice.code == r.code,
                                                        EtfDailyPrice.trading_date == r.trading_date,
                                                        EtfDailyPrice.raw_sha256 == content_hash))
        if same is not None:
            counts["duplicate"] += 1
            continue
        prev = db.scalar(select(EtfDailyPrice).where(EtfDailyPrice.code == r.code,
                                                     EtfDailyPrice.trading_date == r.trading_date)
                         .order_by(EtfDailyPrice.id.desc()).limit(1))
        db.add(EtfDailyPrice(code=r.code, trading_date=r.trading_date, name=r.name, close=r.close, nav_x100=r.nav_x100,
                             index_name=r.index_name, index_value_x100=r.index_value_x100, volume=r.volume,
                             trading_value=r.trading_value, market_cap=r.market_cap, net_assets=r.net_assets,
                             listed_shares=r.listed_shares, provider=provider, source_url=url,
                             raw_sha256=content_hash, supersedes_id=prev.id if prev else None))
        db.flush()
        counts["corrected" if prev else "created"] += 1
    return counts


def _upsert_instrument(db: Session, row: DailyRow) -> None:
    inst = db.get(Instrument, row.code)
    if inst is None:
        db.add(Instrument(code=row.code, name=row.name, market=row.market, source="krx",
                          is_etf=False if row.market == "INDEX" else _looks_like_etf(row.name)))
    elif inst.name != row.name:
        inst.name, inst.updated_at = row.name, utcnow()


_ETF_PREFIXES = ("KODEX", "TIGER", "KBSTAR", "RISE", "ACE", "SOL", "HANARO", "KOSEF", "ARIRANG", "PLUS", "KIWOOM")


def _looks_like_etf(name: str) -> bool:
    """KRX 주식 일별 API에는 ETF가 포함되지 않는 것으로 알려져 있으나, 혹시 섞이면 공시 오연결을 막기 위해 표시."""
    return name.upper().startswith(_ETF_PREFIXES)


def sync_official_daily(db: Session, d: date, provider: KrxDailyProvider | None = None) -> dict:
    provider = provider or KrxDailyProvider()
    info = day_info(db, d)
    summary = {"date": d.isoformat(), "calendar": info.status, "results": {}}
    if info.status == "unknown":
        log_fetch(db, "krx", "official_daily", ProviderResult(PStatus.INVALID, detail=f"캘린더 미확인: {info.reason}"))
        summary["results"]["all"] = "calendar_unknown"
        return summary
    if info.status == "closed":
        log_fetch(db, "krx", "official_daily", ProviderResult(PStatus.CLOSED, detail=info.reason))
        summary["results"]["all"] = PStatus.CLOSED.value
        return summary

    network_down = False
    for market in ("KOSPI", "KOSDAQ"):
        for kind, fn in (("stock", provider.stock_daily), ("index", provider.index_daily)):
            op = f"{kind}_daily:{market}"
            if network_down:
                # 앞선 호출이 재시도까지 시간 초과·연결 실패 → 같은 실행에서 나머지를 기다려 봐야 시간만 쓴다
                # (2026-12-18 개장 전 작업이 호출 5번 × 2분 30초로 12분 걸림). 실제로 부르지 않았으므로 fetch_logs엔 남기지 않는다.
                summary["results"][op] = "skipped_network"
                continue
            res = fn(market, d)
            if res.status == PStatus.NETWORK_ERROR:
                network_down = True
            if res.status == PStatus.EMPTY:
                res = ProviderResult(PStatus.NOT_PUBLISHED, detail="거래일이지만 아직 발행되지 않음", url=res.url)
            if not res.ok:
                log_fetch(db, "krx", op, res)
                summary["results"][op] = res.status.value
                continue
            raw_sha = store_raw(db, "krx", res.url, res.raw_text or "")
            rows = res.data if isinstance(res.data, list) else [res.data]
            counts = {"created": 0, "duplicate": 0, "corrected": 0}
            for r in rows:
                _upsert_instrument(db, r)
                outcome, _ = save_official_row(db, r, "krx", res.url)
                counts[outcome] += 1
            log_fetch(db, "krx", op, res, record_count=len(rows), raw_sha=raw_sha)
            summary["results"][op] = {"status": "ok", **counts}
    if all(isinstance(summary["results"].get(f"stock_daily:{m}"), dict) for m in ("KOSPI", "KOSDAQ")):
        mark_full_day(db, d)
    return summary


FULL_DAYS_KEY = "official_full_days"


def mark_full_day(db: Session, d: date) -> None:
    """그날 KOSPI·KOSDAQ 전체 종목 자료를 모두 받았음을 기록(최근 30일). 공개 상태에는 기록 종목 가격만 남으므로
    '지수가 있다'만으로는 그날 종목 자료를 다 받았는지 알 수 없다."""
    from app.services.settings_store import get_setting, put_setting
    days = set(get_setting(db, FULL_DAYS_KEY).get("days", []))
    days.add(d.isoformat())
    put_setting(db, FULL_DAYS_KEY, {"days": sorted(days)[-30:]})
    db.flush()


def is_full_day(db: Session, d: date) -> bool:
    from app.services.settings_store import get_setting
    return d.isoformat() in get_setting(db, FULL_DAYS_KEY).get("days", [])


def record_observation(db: Session, code: str, res: ProviderResult, requested_at: datetime,
                       received_at: datetime) -> Observation:
    """네이버·KIS 원본 관측 저장. 적격성은 원본 필드와 거래소 캘린더로만 판정한다."""
    provider = (res.meta or {}).get("provider", "naver")
    if res.ok and provider == "kis":
        return _record_kis_observation(db, code, res, requested_at, received_at)
    if not res.ok:
        obs = Observation(code=code, provider=provider, requested_at=requested_at, received_at=received_at,
                          eligible=False, ineligible_reason=f"{res.status.value}: {res.detail}")
        db.add(obs)
        db.flush()
        return obs
    raw_sha = store_raw(db, "naver", res.url, res.raw_text or "")
    q = validate_quote(code, res.data, get_setting(db, "naver_validation"))
    obs = Observation(
        code=code, provider="naver", requested_at=requested_at, received_at=received_at,
        source_time=kst_to_utc_naive(q.source_time) if q.source_time else None, price=q.price,
        market_status=q.market_status, session_type=str(q.session_type) if q.session_type else None,
        exchange_type=q.exchange_code, eligible=q.eligible, ineligible_reason=q.reason, raw_sha256=raw_sha)
    db.add(obs)
    db.flush()
    return obs


def _record_kis_observation(db: Session, code: str, res: ProviderResult, requested_at: datetime,
                            received_at: datetime) -> Observation:
    """KIS 현재가(시장구분 J=KRX). 응답에 체결 시각이 없어 수신 시각을 관측 시각으로 쓰고,
    그 시각이 거래소 캘린더상 KRX 정규장 안일 때만 적격으로 본다."""
    from app.services.calendar import is_in_regular_session
    from app.timeutil import to_kst
    d = res.data or {}
    raw_sha = store_raw(db, "kis", res.url, res.raw_text or "")
    in_session = is_in_regular_session(db, to_kst(received_at))
    reason = None
    if not d.get("price") or d["price"] <= 0:
        reason = "현재가 없음"
    elif d.get("temp_stop") == "Y":
        reason = "임시 정지 종목"
    elif not in_session:
        reason = "KRX 정규장 시간이 아님(또는 캘린더 미확인)"
    obs = Observation(code=code, provider="kis", requested_at=requested_at, received_at=received_at,
                      source_time=received_at, price=d.get("price"), market_status="OPEN" if in_session else "CLOSED",
                      session_type="REGULAR" if in_session else None, exchange_type="KRX", eligible=reason is None,
                      ineligible_reason=reason, raw_sha256=raw_sha)
    db.add(obs)
    db.flush()
    return obs


def provider_status(db: Session) -> list[dict]:
    """관리자 화면: 공급자·작업별 최근 결과와 마지막 성공 시각."""
    out = []
    ops = db.execute(select(FetchLog.provider, FetchLog.operation).distinct()).all()
    for provider, op in ops:
        last = db.scalar(select(FetchLog).where(FetchLog.provider == provider, FetchLog.operation == op)
                         .order_by(FetchLog.id.desc()).limit(1))
        last_ok = db.scalar(select(FetchLog).where(FetchLog.provider == provider, FetchLog.operation == op,
                                                   FetchLog.status == "ok").order_by(FetchLog.id.desc()).limit(1))
        out.append({"provider": provider, "operation": op, "last": last, "last_ok": last_ok})
    return out


def preferred_parent(code: str, name: str, mapping: dict, names: dict[str, str]) -> dict | None:
    """우선주(예: 005935 삼성전자우)는 DART 목록에 종목코드가 없다. 공시는 보통주 회사 이름으로 나오므로
    보통주 코드(앞 5자리 + '0')의 고유번호를 쓴다. 단, 이름이 보통주 회사 이름(DART 또는 종목 마스터)으로
    시작할 때만 연결한다(확인 안 되면 연결하지 않음)."""
    if len(code) != 6 or code.endswith("0"):
        return None
    m = mapping.get(code[:5] + "0")
    if not m or not name:
        return None
    parents = [x for x in (m.get("corp_name"), names.get(code[:5] + "0")) if x]
    return m if any(name.startswith(p) for p in parents) else None


def sync_dart_corp_codes(db: Session, actor: str) -> tuple[int, str | None]:
    """DART 기업 고유번호를 종목 마스터(ETF 제외)에 연결한다. (연결 건수, 실패 사유)"""
    from app.models import Instrument as _Instrument
    from app.providers.dart import DartProvider
    from app.services.audit import audit
    res = DartProvider().corp_codes()
    log_fetch(db, "dart", "corp_codes", res, record_count=len(res.data or {}) if res.ok else 0)
    if not res.ok:
        return 0, f"{res.status.value} {res.detail or ''}".strip()
    n = 0
    insts = list(db.scalars(select(_Instrument).where(_Instrument.is_etf == False)))  # noqa: E712
    names = {i.code: i.name for i in insts}
    for inst in insts:
        m = res.data.get(inst.code) or preferred_parent(inst.code, inst.name, res.data, names)
        if m and inst.corp_code != m["corp_code"]:
            inst.corp_code, n = m["corp_code"], n + 1
    audit(db, actor, "dart.corp_codes", None, {"updated": n})
    return n, None
