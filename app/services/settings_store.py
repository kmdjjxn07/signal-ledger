"""
관리자가 화면에서 바꾸는 운영 설정. 비밀키는 저장하지 않는다(환경변수 전용).
기본값은 '새 서비스의 기본값'이며 과거 시스템 설정을 복원한 것이 아니다.
"""
from __future__ import annotations

from copy import deepcopy

from sqlalchemy.orm import Session

from app.models import Setting

DEFAULTS: dict[str, dict] = {
    # 개장 전·마감 후 브리핑 시각은 관리자가 정한다. 비어 있으면 해당 작업은 예약되지 않는다.
    "schedule": {
        "pre_brief_time": None,          # 예: "08:10"
        "close_brief_time": None,        # 예: "16:20"
        "settlement_time": None,         # 예: "17:00"
        "intraday_audit_hours": [10, 11, 12, 13, 14, 15],
        "engine_interval_min": 10,
        # DART 공시 감시: 거래일 이 시간 범위에서 interval 분마다(외부 실행 신호가 올 때) 한 번씩
        "dart_watch_start": "07:30",
        "dart_watch_end": "18:30",
        "dart_watch_interval_min": 30,
    },
    # 네이버 원본 응답 검증 기준. 실제 응답을 probe로 확인한 뒤 소유자가 확정해야 한다.
    "naver_validation": {
        "confirmed_by_owner": False,
        "code_fields": ["itemCode", "code"],
        "price_field": "closePrice",
        "time_field": "localTradedAt",
        "market_status_field": "marketStatus",
        "session_type_field": "marketSessionType",
        "exchange_type_field": "stockExchangeType",
        "allowed_market_status": ["OPEN"],
        "allowed_session_types": ["REGULAR"],
        "allowed_exchange_codes": ["KS", "KQ"],
        "forbidden_fields_as_price": ["overMarketPriceInfo", "integratedPriceInfo"],
    },
    "paper_defaults": {
        "initial_capital": 1_000_000,
        "duration_trading_days": 5,
        # 최대 보유 종목·종목당 비중·거래비용은 실험마다 자동(제한 없음·실제 수수료 고정, 2026-12-16 소유자 결정)
        "fill_window_sec": 120,
        # 규칙 기반 판단(rules-hypothesis-v1, AI 판단기가 없을 때): 손절선 = 직전 공식 종가 -8%, 기대 시나리오 +16%
        "stop_loss_bp": 800,
        "reward_bp": 1600,
        "take_profit_bp": 0,  # 익절 규칙(평균 매수가 대비 이만큼 오르면 매도). 0 = 꺼짐 — 켤지는 소유자 결정
        # 2026-12-16 소유자 결정: 손실 한도·업종 한도 없이 손절선(stop_loss_bp)만 둔다 → 한 종목 풀매수 가능.
        # (예전 값: 손실 한도 NAV 1% = 100, 업종 합계 50% = 5000)
        "max_loss_bp_of_nav": 10_000,  # 한 번 매수에서 손절선까지 갔을 때 손실(비용 포함) 한도, NAV 대비
        "max_sector_bp": 10_000,       # 같은 업종 합계 비중 한도
        # 2026-12-16 소유자 결정: 가격 손절 없음(성과는 종료일 수익률로만), 떨어지면 추가매수.
        "price_stop_enabled": False,  # True면 예전처럼 손절선(stop_loss_bp) 아래에서 매도
        "add_on_drop_bp": 1000,       # 평균 매수가보다 10% 이상 낮으면 추가매수
        "add_on_cash_bp": 5000,       # 추가매수 때 남은 현금의 50%를 씀
        "initial_deploy_bp": 7000,    # 처음 살 때 자산의 70%까지(나머지는 추가매수용 현금)
        "close_fill_buffer_bp": 500,  # 종가 체결 수량을 잡을 때 가정하는 가격 상승 여유(5%)
        "exploration_min_bp": 1000,
        "exploration_max_bp": 1500,
    },
    "hypothesis_defaults": {"short_trading_days": 3, "medium_trading_days": 20, "max_active": 3,
                            "max_active_exploration": 1},
    "ai": {"enabled": False, "provider": "gemini"},
}


def get_setting(db: Session, key: str) -> dict:
    row = db.get(Setting, key)
    merged = deepcopy(DEFAULTS.get(key, {}))
    if row is not None:
        merged.update(row.value)
    return merged


def put_setting(db: Session, key: str, value: dict) -> None:
    row = db.get(Setting, key)
    if row is None:
        db.add(Setting(key=key, value=value))
    else:
        row.value = {**row.value, **value}
