"""
ETF 검증 숫자 계산(설계 guide/ETF_설계.md 3장 E2·E3·E4, 5장 3단계).

- 실행기가 KRX 공식 ETF 일별 자료(etf_daily_prices)로 직접 계산한다. AI가 적은 숫자는 쓰지 않는다.
- 기간 안의 거래일(거래소 캘린더로 확인된 날만)에 자료가 하나라도 없으면 채우지 않고 '자료 부족'으로 돌려준다.
- 정정값이 있으면 그 날의 가장 최근 행(정정본)을 쓴다.
"""
from __future__ import annotations

import math
from datetime import date, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import EtfDailyPrice
from app.services.calendar import day_info

PREMIUM_DAYS = 20
TRACKING_DAYS = 60
LIQUIDITY_DAYS = 20
ANNUALIZE = 252

# 기본 통과 기준(설계 초안). 바꾸려면 소유자 결정 필요.
LIMITS = {
    "premium_pct_domestic": 0.5,
    "premium_pct_overseas": 1.0,
    "tracking_error_pctp": 2.0,
    "min_avg_trading_value": 1_000_000_000,
    "min_net_assets": 50_000_000_000,
}


def last_trading_days(db: Session, as_of: date, n: int) -> list[date] | None:
    """as_of를 포함해 거슬러 n개 거래일(오래된 순). 캘린더 미확인 날을 만나면 None(추측하지 않음)."""
    out: list[date] = []
    d = as_of
    for _ in range(n * 3 + 30):
        info = day_info(db, d)
        if info.status == "unknown":
            return None
        if info.is_trading:
            out.append(d)
            if len(out) == n:
                return list(reversed(out))
        d -= timedelta(days=1)
    return None


def _rows(db: Session, code: str, days: list[date]) -> dict[date, EtfDailyPrice]:
    rows = db.scalars(select(EtfDailyPrice).where(EtfDailyPrice.code == code,
                                                  EtfDailyPrice.trading_date.in_(days))
                      .order_by(EtfDailyPrice.id)).all()
    latest: dict[date, EtfDailyPrice] = {}
    for r in rows:
        latest[r.trading_date] = r  # id 순이므로 마지막이 정정본
    return latest


def _window(db: Session, code: str, as_of: date, n: int) -> tuple[list[EtfDailyPrice] | None, str]:
    days = last_trading_days(db, as_of, n)
    if days is None:
        return None, "거래소 캘린더 미확인 날짜가 있어 기간을 정할 수 없음"
    got = _rows(db, code, days)
    missing = [d for d in days if d not in got]
    if missing:
        return None, f"{n}거래일 중 {len(missing)}일 자료 없음(첫 누락 {missing[0].isoformat()})"
    return [got[d] for d in days], ""


def _insufficient(reason: str) -> dict:
    return {"status": "insufficient", "reason": reason}


def premium(db: Session, code: str, as_of: date, n: int = PREMIUM_DAYS) -> dict:
    """E2 괴리율: (종가 - NAV) / NAV. n거래일 평균 절댓값(%)과 최대 절댓값."""
    rows, why = _window(db, code, as_of, n)
    if rows is None:
        return _insufficient(why)
    vals = []
    for r in rows:
        if not r.nav_x100:
            return _insufficient(f"{r.trading_date.isoformat()} NAV 없음")
        nav = r.nav_x100 / 100
        vals.append((r.close - nav) / nav * 100)
    return {"status": "ok", "days": n, "from": rows[0].trading_date.isoformat(), "to": rows[-1].trading_date.isoformat(),
            "avg_abs_pct": round(sum(abs(v) for v in vals) / n, 4), "max_abs_pct": round(max(abs(v) for v in vals), 4)}


def tracking_error(db: Session, code: str, as_of: date, n: int = TRACKING_DAYS) -> dict:
    """E3 추적오차: NAV 일간 수익률 - 기초지수 일간 수익률의 표준편차(표본), 연율(√252), %p.
    n개 수익률에는 n+1거래일 자료가 필요하다."""
    rows, why = _window(db, code, as_of, n + 1)
    if rows is None:
        return _insufficient(why)
    diffs = []
    for prev, cur in zip(rows, rows[1:]):
        if not (prev.nav_x100 and cur.nav_x100 and prev.index_value_x100 and cur.index_value_x100):
            return _insufficient(f"{cur.trading_date.isoformat()} NAV 또는 기초지수 값 없음")
        diffs.append(cur.nav_x100 / prev.nav_x100 - cur.index_value_x100 / prev.index_value_x100)
    mean = sum(diffs) / len(diffs)
    sd = math.sqrt(sum((x - mean) ** 2 for x in diffs) / (len(diffs) - 1))
    return {"status": "ok", "days": n, "from": rows[1].trading_date.isoformat(), "to": rows[-1].trading_date.isoformat(),
            "tracking_error_pctp": round(sd * math.sqrt(ANNUALIZE) * 100, 4)}


def liquidity(db: Session, code: str, as_of: date, n: int = LIQUIDITY_DAYS) -> dict:
    """E4 유동성·규모: n거래일 평균 거래대금(원)과 마지막 날 순자산총액(원)."""
    rows, why = _window(db, code, as_of, n)
    if rows is None:
        return _insufficient(why)
    if any(r.trading_value is None for r in rows):
        return _insufficient("거래대금 없는 날이 있음")
    if rows[-1].net_assets is None:
        return _insufficient(f"{rows[-1].trading_date.isoformat()} 순자산총액 없음")
    return {"status": "ok", "days": n, "avg_trading_value": sum(r.trading_value for r in rows) // n,
            "net_assets": rows[-1].net_assets}


def numeric_checks(db: Session, code: str, as_of: date, *, overseas: bool | None) -> dict:
    """E2~E4 숫자 판정. overseas(해외 지수형 여부)를 모르면 E2는 판정하지 않고 값만 남긴다.
    결과: 항목별 {'result': 'pass'|'fail'|'insufficient', ...}. 자료가 모자라면 통과가 아니라 '자료 부족'."""
    out: dict[str, dict] = {}
    p = premium(db, code, as_of)
    if p["status"] != "ok":
        out["E2"] = {"result": "insufficient", **p}
    elif overseas is None:
        out["E2"] = {"result": "insufficient", "reason": "국내/해외 구분 미확인(E1 확인 필요)", **p}
    else:
        lim = LIMITS["premium_pct_overseas" if overseas else "premium_pct_domestic"]
        out["E2"] = {"result": "pass" if p["avg_abs_pct"] <= lim else "fail", "limit_pct": lim, **p}
    t = tracking_error(db, code, as_of)
    if t["status"] != "ok":
        out["E3"] = {"result": "insufficient", **t}
    else:
        lim = LIMITS["tracking_error_pctp"]
        out["E3"] = {"result": "pass" if t["tracking_error_pctp"] <= lim else "fail", "limit_pctp": lim, **t}
    q = liquidity(db, code, as_of)
    if q["status"] != "ok":
        out["E4"] = {"result": "insufficient", **q}
    else:
        ok = q["avg_trading_value"] >= LIMITS["min_avg_trading_value"] and q["net_assets"] >= LIMITS["min_net_assets"]
        out["E4"] = {"result": "pass" if ok else "fail", "min_avg_trading_value": LIMITS["min_avg_trading_value"],
                     "min_net_assets": LIMITS["min_net_assets"], **q}
    return out


def daily_premiums(db: Session, code: str, as_of: date, n: int = PREMIUM_DAYS) -> dict:
    """화면용 날짜별 괴리율(%). 최근 n거래일 중 자료가 있는 날만 값을 주고, 없는 날은 빈칸으로 남긴다(채우지 않음).
    캘린더 미확인 날짜가 끼면 기간을 정할 수 없으므로 빈 목록."""
    days = last_trading_days(db, as_of, n)
    if days is None:
        return {"days": [], "missing": [], "reason": "거래소 캘린더 미확인 날짜가 있어 기간을 정할 수 없음"}
    got = _rows(db, code, days)
    out, missing = [], []
    for d in days:
        r = got.get(d)
        if r is None or not r.nav_x100:
            missing.append(d)
            out.append({"date": d, "pct": None})
            continue
        nav = r.nav_x100 / 100
        out.append({"date": d, "pct": round((r.close - nav) / nav * 100, 4)})
    return {"days": out, "missing": missing, "reason": ""}
