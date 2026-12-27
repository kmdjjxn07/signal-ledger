"""
금액·수량·비율 계산. 부동소수점을 쓰지 않는다.
- 금액: 원 단위 정수
- 가격: 원 단위 정수 (KRX 주식 가격은 원 단위 정수)
- 비율: bp(1/10000) 정수
- 화면용 백분율: Decimal 문자열
"""
from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal


def ceil_div(a: int, b: int) -> int:
    if b <= 0:
        raise ValueError("나눗수는 양수여야 합니다")
    return -((-a) // b)


def trade_cost(notional_krw: int, cost_bps: int) -> int:
    """거래비용 = 거래금액 × bp / 10000, 원 단위 올림(보수적)."""
    if notional_krw < 0 or cost_bps < 0:
        raise ValueError("음수 금액·비용은 허용하지 않습니다")
    return ceil_div(notional_krw * cost_bps, 10000)


# 실제 거래비용(2026-12-16 소유자 결정으로 고정). 실험에 cost_model="krx-real-2026"으로 기록된다.
#  - 매매 수수료: 한국투자증권 뱅키스 온라인 국내주식 0.0140527% (매수·매도 모두)
#  - 증권거래세: 매도 시 0.20% (2026-01-01 양도분부터 코스피 0.05% + 농어촌특별세 0.15%, 코스닥 0.20%)
#  - ETF(상장지수펀드) 매도: 증권거래세 없음(증권거래세법상 비과세). 수수료는 주식과 같게 둔다(소유자가 정한 값).
#  - 원 미만 절사(증권사·세금 계산 관행)
REAL_COST_MODEL = "krx-real-2026"
REAL_COMMISSION_PPB = 140_527      # 0.0140527% = 140,527 / 10^9
REAL_SELL_TAX_PPB = 2_000_000      # 0.20% = 2,000,000 / 10^9


def real_trade_cost(notional_krw: int, side: str, *, etf: bool = False) -> int:
    if notional_krw < 0:
        raise ValueError("음수 금액은 허용하지 않습니다")
    if side not in ("buy", "sell"):
        raise ValueError("side는 buy 또는 sell")
    cost = notional_krw * REAL_COMMISSION_PPB // 1_000_000_000
    if side == "sell" and not etf:
        cost += notional_krw * REAL_SELL_TAX_PPB // 1_000_000_000
    return cost


def experiment_cost(exp, side: str, notional_krw: int, *, etf: bool = False) -> int:  # noqa: ANN001
    """실험에 기록된 비용 방식대로 계산. 예전 실험(flat-bps-v1)은 등록 때 정한 bp를 그대로 쓴다.
    etf=True면 실제 비용 방식에서 매도세를 빼고 계산한다(예전 방식은 bp 하나라 구분 없음)."""
    if getattr(exp, "cost_model", None) == REAL_COST_MODEL:
        return real_trade_cost(notional_krw, side, etf=etf)
    return trade_cost(notional_krw, exp.cost_bps)


def pct_change(new: int, base: int, places: int = 2) -> Decimal:
    """(new/base - 1) × 100 을 Decimal로 계산."""
    if base <= 0:
        raise ValueError("기준값은 양수여야 합니다")
    value = (Decimal(new) / Decimal(base) - Decimal(1)) * Decimal(100)
    return value.quantize(Decimal(1).scaleb(-places), rounding=ROUND_HALF_UP)


def ratio_pct(part: int, whole: int, places: int = 1) -> Decimal | None:
    if whole == 0:
        return None
    return (Decimal(part) * 100 / Decimal(whole)).quantize(Decimal(1).scaleb(-places), rounding=ROUND_HALF_UP)


def fmt_krw(v: int | None) -> str:
    if v is None:
        return "확인 안 됨"
    return f"{v:,}원"


def fmt_pct(v: Decimal | None, signed: bool = True) -> str:
    if v is None:
        return "확인 안 됨"
    return f"{v:+}%" if signed else f"{v}%"


def parse_krw_int(text: str) -> int:
    """'55,000' 같은 문자열을 정수로. 소수점이 있으면 거부(추측해서 반올림하지 않음)."""
    cleaned = str(text).replace(",", "").strip()
    if not cleaned or not cleaned.lstrip("-").isdigit():
        raise ValueError(f"정수 가격이 아닙니다: {text!r}")
    return int(cleaned)
