"""
당일 종목별 투자자 수급 — 한국투자증권 KIS Developers Open API(시세 조회 전용).

두 종류를 구분해 저장한다(섞지 않는다).
- 잠정(가집계) HHPTJ04160200 '종목별 외인기관 추정가집계'
    증권사 직원이 장중에 집계·입력한 값을 단순 누계한 추정치. 입력 시각(공식 예제 안내):
    외국인 09:30·11:20·13:20·14:30 / 기관 10:00·11:20·13:20·14:30(사정에 따라 변동).
    단위: 주(수량). scope="KIS_ESTIMATE", is_provisional=True
- 확정 FHKST01010900 '주식현재가 투자자' (시장구분 J = KRX)
    당일분은 장 종료 후 제공. 응답의 영업일자가 요청 거래일과 같을 때만 저장(전일 자료 대체 금지).
    단위: 주(수량). scope="KRX_REGULAR", is_provisional=False
    (거래대금 필드도 있지만 단위를 공식 문서로 확인하지 못해 저장하지 않는다)

안전: KIS 키는 원래 실제 주문도 가능한 키다. 이 모듈은 아래 ALLOWED_PATHS(토큰·시세 조회)만 호출하고
그 밖의 경로(주문·계좌 등)는 요청을 만들기 전에 거부한다. 원본 응답은 해시만 남긴다.

⚠ 작성 환경에서 KIS에 접속할 수 없어 실제 응답으로 검증하지 못했다. 필드·경로는 한국투자증권 공식 저장소
(koreainvestment/open-trading-api examples_llm) 기준. 운영 전 `python -m app.cli probe-kis --code 005930`.
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from datetime import date, datetime

from app.config import get_settings
from app.providers.base import HttpClient, ProviderResult, PStatus

BASE = "https://openapi.koreainvestment.com:9443"
HOST = ("openapi.koreainvestment.com",)
TOKEN_PATH = "/oauth2/tokenP"
CONFIRMED_PATH = "/uapi/domestic-stock/v1/quotations/inquire-investor"
ESTIMATE_PATH = "/uapi/domestic-stock/v1/quotations/investor-trend-estimate"
QUOTE_PATH = "/uapi/domestic-stock/v1/quotations/inquire-price"
ALLOWED_PATHS = frozenset({TOKEN_PATH, CONFIRMED_PATH, ESTIMATE_PATH, QUOTE_PATH})

SCOPE_CONFIRMED = "KRX_REGULAR"
SCOPE_ESTIMATE = "KIS_ESTIMATE"
ACCEPTED_SCOPES = (SCOPE_CONFIRMED, SCOPE_ESTIMATE)

REQUIRED_FIELDS = {"code", "trading_date", "checked_at", "scope", "investor_type", "net_qty", "unit",
                   "is_provisional"}


class FlowProvider:
    """미설정 기본값."""
    name = "flows-unconfigured"
    grade = "B"

    def fetch_estimate(self, code: str, d: date, now: datetime) -> ProviderResult:
        return ProviderResult(PStatus.NOT_CONFIGURED, detail="KIS_APP_KEY/KIS_APP_SECRET 없음")

    def fetch_confirmed(self, code: str, d: date, now: datetime) -> ProviderResult:
        return ProviderResult(PStatus.NOT_CONFIGURED, detail="KIS_APP_KEY/KIS_APP_SECRET 없음")


def _int_or_none(v) -> int | None:  # noqa: ANN001
    s = str(v if v is not None else "").replace(",", "").strip()
    if s in ("", "-"):
        return None
    try:
        return int(s)
    except ValueError:
        return None


def _json(res: ProviderResult):  # noqa: ANN202
    try:
        return json.loads(res.raw_text or "")
    except ValueError:
        return None


@dataclass
class _Token:
    value: str


class KisFlowProvider(FlowProvider):
    name = "kis"
    grade = "B"

    def __init__(self, http: HttpClient | None = None):
        s = get_settings()
        self.app_key, self.app_secret = s.kis_app_key, s.kis_app_secret
        self.http = http or HttpClient()
        self._token: _Token | None = None

    # -- 안전한 호출만
    def _url(self, path: str) -> str:
        if path not in ALLOWED_PATHS:
            raise PermissionError(f"KIS 허용 경로가 아님(주문·계좌 API 차단): {path}")
        return BASE + path

    def _auth(self) -> ProviderResult | None:
        if self._token:
            return None
        res = self.http.post_json(self._url(TOKEN_PATH), json_body={
            "grant_type": "client_credentials", "appkey": self.app_key, "appsecret": self.app_secret},
            allowed_hosts=HOST)
        if not res.ok:
            return res
        body = _json(res)
        tok = body.get("access_token") if isinstance(body, dict) else None
        if not tok:
            return ProviderResult(PStatus.AUTH_FAILED, detail="접근토큰 없음")
        self._token = _Token(tok)
        return None

    def _get(self, path: str, tr_id: str, params: dict) -> ProviderResult:
        err = self._auth()
        if err is not None:
            return err
        res = self.http.get(self._url(path), params=params, allowed_hosts=HOST, headers={
            "authorization": f"Bearer {self._token.value}", "appkey": self.app_key, "appsecret": self.app_secret,
            "tr_id": tr_id, "custtype": "P", "content-type": "application/json; charset=utf-8"})
        if not res.ok:
            return res
        body = _json(res)
        if not isinstance(body, dict):
            return ProviderResult(PStatus.INVALID, detail="JSON 응답이 아님")
        if str(body.get("rt_cd", "")) != "0":
            msg = str(body.get("msg1") or body.get("msg_cd") or "rt_cd≠0")[:200]
            status = PStatus.AUTH_FAILED if "token" in msg.lower() or "토큰" in msg else PStatus.INVALID
            return ProviderResult(status, detail=f"KIS 응답 오류: {msg}")
        return ProviderResult(PStatus.OK, data=body, http_status=res.http_status)

    @staticmethod
    def _hash(body) -> str:  # noqa: ANN001
        return hashlib.sha256(json.dumps(body, ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()

    def fetch_estimate(self, code: str, d: date, now: datetime) -> ProviderResult:
        if not (self.app_key and self.app_secret):
            return super().fetch_estimate(code, d, now)
        res = self._get(ESTIMATE_PATH, "HHPTJ04160200", {"MKSC_SHRN_ISCD": code})
        if not res.ok:
            return res
        rows = res.data.get("output2")
        if not isinstance(rows, list):
            return ProviderResult(PStatus.INVALID, detail="output2(가집계 목록)가 없음")
        if not rows:
            return ProviderResult(PStatus.EMPTY, detail="아직 가집계 입력 전")
        # 가장 최근 입력 구간(bsop_hour_gb 최대) 한 줄을 쓴다. 의미 해석이 불분명한 값은 저장하지 않는다.
        valid = [r for r in rows if _int_or_none(r.get("bsop_hour_gb")) is not None]
        if not valid:
            return ProviderResult(PStatus.INVALID, detail="입력구분(bsop_hour_gb) 없음")
        latest = max(valid, key=lambda r: _int_or_none(r["bsop_hour_gb"]))
        raw = self._hash(res.data)
        recs = []
        for inv, key in (("foreign", "frgn_fake_ntby_qty"), ("institution", "orgn_fake_ntby_qty")):
            q = _int_or_none(latest.get(key))
            if q is None:
                continue
            recs.append({"code": code, "trading_date": d, "checked_at": now, "scope": SCOPE_ESTIMATE,
                         "investor_type": inv, "net_qty": q, "unit": "SHARES", "is_provisional": True,
                         "raw_sha256": raw, "note": f"가집계 입력구분 {latest.get('bsop_hour_gb')}"})
        if not recs:
            return ProviderResult(PStatus.INVALID, detail="가집계 수량 필드 없음")
        return ProviderResult(PStatus.OK, data=recs)

    def fetch_confirmed(self, code: str, d: date, now: datetime) -> ProviderResult:
        if not (self.app_key and self.app_secret):
            return super().fetch_confirmed(code, d, now)
        res = self._get(CONFIRMED_PATH, "FHKST01010900", {"FID_COND_MRKT_DIV_CODE": "J", "FID_INPUT_ISCD": code})
        if not res.ok:
            return res
        rows = res.data.get("output")
        if not isinstance(rows, list):
            return ProviderResult(PStatus.INVALID, detail="output(일별 목록)이 없음")
        want = d.strftime("%Y%m%d")
        row = next((r for r in rows if str(r.get("stck_bsop_date")) == want), None)
        if row is None:
            return ProviderResult(PStatus.NOT_PUBLISHED, detail="당일 확정 수급 미발표(장 종료 후 제공)")
        raw = self._hash(res.data)
        recs = []
        for inv, key in (("foreign", "frgn_ntby_qty"), ("institution", "orgn_ntby_qty"),
                         ("individual", "prsn_ntby_qty")):
            q = _int_or_none(row.get(key))
            if q is None:
                continue
            recs.append({"code": code, "trading_date": d, "checked_at": now, "scope": SCOPE_CONFIRMED,
                         "investor_type": inv, "net_qty": q, "unit": "SHARES", "is_provisional": False,
                         "raw_sha256": raw, "note": "확정(장 종료 후)"})
        if not recs:
            return ProviderResult(PStatus.INVALID, detail="확정 수량 필드 없음")
        return ProviderResult(PStatus.OK, data=recs)


class KisQuoteProvider(KisFlowProvider):
    """장중 현재가(FHKST01010100 주식현재가 시세, 시장구분 J=KRX). 모의 체결 관측용.
    응답에 체결 시각 필드가 없어, 응답을 받은 시각을 관측 시각으로 쓴다(Observation.source_time = 수신 시각)."""
    name = "kis"

    @property
    def enabled(self) -> bool:
        return bool(self.app_key and self.app_secret)

    def fetch(self, code: str) -> ProviderResult:
        if not self.enabled:
            return ProviderResult(PStatus.NOT_CONFIGURED, detail="KIS_APP_KEY/KIS_APP_SECRET 없음",
                                  meta={"provider": "kis"})
        res = self._get(QUOTE_PATH, "FHKST01010100", {"FID_COND_MRKT_DIV_CODE": "J", "FID_INPUT_ISCD": code})
        if not res.ok:
            res.meta = {**(res.meta or {}), "provider": "kis"}
            return res
        out = res.data.get("output") if isinstance(res.data, dict) else None
        if not isinstance(out, dict):
            return ProviderResult(PStatus.INVALID, detail="output(현재가)이 없음", meta={"provider": "kis"})
        price = _int_or_none(out.get("stck_prpr"))
        data = {"price": price, "open": _int_or_none(out.get("stck_oprc")), "high": _int_or_none(out.get("stck_hgpr")),
                "low": _int_or_none(out.get("stck_lwpr")), "volume": _int_or_none(out.get("acml_vol")),
                "temp_stop": str(out.get("temp_stop_yn") or "").upper(), "status_code": out.get("iscd_stat_cls_code"),
                "raw_sha256": self._hash(res.data)}
        return ProviderResult(PStatus.OK, data=data, url=BASE + QUOTE_PATH,
                              raw_text=json.dumps(res.data, ensure_ascii=False), meta={"provider": "kis"})


def get_quote_provider():  # noqa: ANN201
    """장중 체결 관측 공급자: KIS 키가 있으면 KIS, 없으면 네이버(이용조건 확인 전까지 꺼짐)."""
    s = get_settings()
    if s.kis_app_key and s.kis_app_secret:
        return KisQuoteProvider()
    from app.providers.naver import NaverQuoteProvider
    return NaverQuoteProvider()


def get_flow_provider() -> FlowProvider:
    s = get_settings()
    return KisFlowProvider() if (s.kis_app_key and s.kis_app_secret) else FlowProvider()


def validate_flow_record(rec: dict, code: str, d: date) -> str | None:
    """적격이면 None, 아니면 사유."""
    missing = REQUIRED_FIELDS - set(rec)
    if missing:
        return f"필수 필드 누락: {sorted(missing)}"
    if rec["code"] != code:
        return "종목코드 불일치"
    if rec["trading_date"] != d:
        return "거래일 불일치(전일 자료 대체 금지)"
    if rec["scope"] not in ACCEPTED_SCOPES:
        return "허용 범위(KRX 정규장 확정 / KIS 가집계)가 아님"
    if rec["scope"] == SCOPE_ESTIMATE and not rec["is_provisional"]:
        return "가집계는 반드시 잠정으로 표시"
    if rec["unit"] != "SHARES" or not isinstance(rec["net_qty"], int):
        return "단위(주)·정수 수량 아님"
    if getattr(rec["checked_at"], "tzinfo", None) is None:
        return "확인시각에 시간대 없음"
    return None
