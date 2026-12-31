import io
import zipfile
from datetime import date

import httpx

from app.providers.base import PStatus, _strip_secret_params
from app.providers.dart import DartProvider
from app.providers.krx import KrxDailyProvider
from app.providers.naver import NaverQuoteProvider, validate_quote
from app.services.settings_store import DEFAULTS
from tests.conftest import add_instrument, json_response, naver_payload

D = date(2026, 11, 24)
STOCK_ROW = {"BAS_DD": "20261124", "ISU_CD": "005930", "ISU_NM": "테스트전자", "TDD_CLSPRC": "70,000",
             "TDD_OPNPRC": "69,000", "TDD_HGPRC": "71,000", "TDD_LWPRC": "68,500", "ACC_TRDVOL": "1,234",
             "ACC_TRDVAL": "86,380,000", "MKTCAP": "1,000,000,000"}


def test_krx_not_configured_without_key():
    assert KrxDailyProvider(api_key="").stock_daily("KOSPI", D).status == PStatus.NOT_CONFIGURED


def test_krx_distinguishes_empty_auth_forbidden_network(mock_http):
    cases = {
        "empty": (lambda r: json_response({"OutBlock_1": []}), PStatus.EMPTY),
        "auth": (lambda r: httpx.Response(401), PStatus.AUTH_FAILED),
        "forbidden": (lambda r: httpx.Response(403), PStatus.FORBIDDEN),
        "redirect": (lambda r: httpx.Response(302, headers={"location": "https://evil.test/"}), PStatus.INVALID),
    }
    for name, (handler, expected) in cases.items():
        res = KrxDailyProvider(http=mock_http(handler), api_key="k").stock_daily("KOSPI", D)
        assert res.status == expected, name

    def boom(r):
        raise httpx.ConnectError("down")
    assert KrxDailyProvider(http=mock_http(boom), api_key="k").stock_daily("KOSPI", D).status == PStatus.NETWORK_ERROR


def test_krx_parses_rows_and_rejects_wrong_date(mock_http):
    other = {**STOCK_ROW, "ISU_CD": "000660", "BAS_DD": "20261123"}
    res = KrxDailyProvider(http=mock_http(lambda r: json_response({"OutBlock_1": [STOCK_ROW, other]})),
                           api_key="k").stock_daily("KOSPI", D)
    assert res.ok and len(res.data) == 1 and res.data[0].close == 70000 and res.data[0].volume == 1234
    assert "제외" in res.detail


def test_krx_index_scaled(mock_http):
    row = {"BAS_DD": "20261124", "IDX_NM": "코스피", "CLSPRC_IDX": "2,650.32", "ACC_TRDVOL": "100", "ACC_TRDVAL": "200"}
    res = KrxDailyProvider(http=mock_http(lambda r: json_response({"OutBlock_1": [row]})), api_key="k").index_daily("KOSPI", D)
    assert res.ok and res.data.close == 265032 and res.data.scale == 100


def test_secret_params_stripped_from_logged_url():
    assert "crtfc_key" not in _strip_secret_params("https://x.test/a?crtfc_key=SECRET&corp_code=1")


def test_dart_corp_codes_and_other_company_filtered(mock_http):
    xml = ("<result><list><corp_code>00126380</corp_code><corp_name>테스트전자</corp_name><stock_code>005930</stock_code></list>"
           "<list><corp_code>99999999</corp_code><corp_name>비상장</corp_name><stock_code> </stock_code></list></result>")
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("CORPCODE.xml", xml)
    res = DartProvider(http=mock_http(lambda r: httpx.Response(200, content=buf.getvalue())), api_key="k").corp_codes()
    assert res.ok and res.data == {"005930": {"corp_code": "00126380", "corp_name": "테스트전자"}}

    payload = {"status": "000", "list": [
        {"corp_code": "00126380", "rcept_no": "1", "report_nm": "주요사항", "rcept_dt": "20261124"},
        {"corp_code": "11111111", "rcept_no": "2", "report_nm": "다른 회사", "rcept_dt": "20261124"}]}
    res = DartProvider(http=mock_http(lambda r: json_response(payload)), api_key="k").disclosures("00126380", D, D)
    assert [x["rcept_no"] for x in res.data] == ["1"]
    res = DartProvider(http=mock_http(lambda r: json_response({"status": "013", "message": "없음"})), api_key="k") \
        .disclosures("00126380", D, D)
    assert res.status == PStatus.EMPTY
    res = DartProvider(http=mock_http(lambda r: json_response({"status": "010"})), api_key="k").disclosures("00126380", D, D)
    assert res.status == PStatus.AUTH_FAILED


def test_naver_validation_rules():
    rules = {**DEFAULTS["naver_validation"], "confirmed_by_owner": True}
    ok = validate_quote("005930", naver_payload(), rules)
    assert ok.eligible and ok.price == 70000  # overMarketPriceInfo(99,999)는 가격으로 쓰지 않음
    assert not validate_quote("005930", naver_payload(session="AFTER_MARKET"), rules).eligible
    assert not validate_quote("005930", naver_payload(status="CLOSE"), rules).eligible
    assert not validate_quote("005930", naver_payload(t="2026-11-24T10:00:30"), rules).eligible  # 시간대 없음
    assert not validate_quote("000660", naver_payload(), rules).eligible  # 코드 불일치
    assert not validate_quote("005930", naver_payload(exch="NXT"), rules).eligible
    no_session = naver_payload()
    del no_session["datas"][0]["marketSessionType"]
    assert "세션" in validate_quote("005930", no_session, rules).reason
    unconfirmed = validate_quote("005930", naver_payload(), DEFAULTS["naver_validation"])
    assert not unconfirmed.eligible and "확정" in unconfirmed.reason


def test_naver_disabled_by_default():
    assert NaverQuoteProvider(enabled=False).fetch("005930").status == PStatus.NOT_CONFIGURED


def test_official_sync_dedupe_correction_and_failure_preserves(calendar_2026, mock_http):
    from app.models import FetchLog, OfficialPrice
    from app.services.market_data import latest_official, sync_official_daily
    db = calendar_2026
    rows = {"OutBlock_1": [STOCK_ROW]}
    idx = {"OutBlock_1": [{"BAS_DD": "20261124", "IDX_NM": "코스피", "CLSPRC_IDX": "2,650.32"},
                          {"BAS_DD": "20261124", "IDX_NM": "코스닥", "CLSPRC_IDX": "845.10"}]}

    def handler(r):
        return json_response(idx if "/idx/" in r.url.path else rows)
    prov = KrxDailyProvider(http=mock_http(handler), api_key="k")
    sync_official_daily(db, D, prov)
    sync_official_daily(db, D, prov)  # 같은 내용 → 중복 저장 안 함
    db.commit()
    assert db.query(OfficialPrice).filter_by(code="005930").count() == 1
    rows["OutBlock_1"] = [{**STOCK_ROW, "TDD_CLSPRC": "70,100"}]  # 정정
    sync_official_daily(db, D, prov)
    db.commit()
    latest = latest_official(db, "005930", D)
    assert latest.close == 70100 and latest.supersedes_id is not None
    fail = KrxDailyProvider(http=mock_http(lambda r: httpx.Response(401)), api_key="k")
    sync_official_daily(db, D, fail)
    db.commit()
    assert latest_official(db, "005930", D).close == 70100  # 실패가 성공값을 덮지 않음
    assert db.query(FetchLog).filter_by(status="auth_failed").count() >= 1
    # 휴장일과 미발행 구분
    sync_official_daily(db, date(2026, 12, 25), prov)
    assert db.query(FetchLog).filter_by(status="closed").count() == 1
    empty = KrxDailyProvider(http=mock_http(lambda r: json_response({"OutBlock_1": []})), api_key="k")
    sync_official_daily(db, date(2026, 11, 25), empty)
    assert db.query(FetchLog).filter_by(status="not_published").count() >= 1


def test_etf_not_linked_to_disclosures(calendar_2026):
    from app.services.briefings import _disclosure_facts
    db = calendar_2026
    add_instrument(db, "091160", "KODEX 테스트", etf=True)
    import app.providers.dart as dart_mod
    orig = dart_mod.DartProvider.__init__

    def fake_init(self, http=None, api_key=None):
        orig(self, http=http, api_key="k")
    dart_mod.DartProvider.__init__ = fake_init
    try:
        facts, status = _disclosure_facts(db, ["091160"], D, D)
    finally:
        dart_mod.DartProvider.__init__ = orig
    assert facts == [] and status[0]["status"] == "skipped"


# ---------------------------------------------------------------- KIS 수급(조회 전용)

def _kis_transport(handler):
    import httpx
    return httpx.MockTransport(handler)


def _kis_provider(monkeypatch, handler):
    from app.providers.base import HttpClient
    from app.providers.flows import KisFlowProvider
    monkeypatch.setenv("KIS_APP_KEY", "app-key-123456")
    monkeypatch.setenv("KIS_APP_SECRET", "app-secret-123456")
    return KisFlowProvider(http=HttpClient(transport=_kis_transport(handler)))


def test_kis_estimate_and_confirmed_parsing(monkeypatch):
    import json as _json
    from datetime import date, datetime

    import httpx

    from app.providers.flows import validate_flow_record
    from app.timeutil import KST
    seen = []

    def handler(req: httpx.Request):
        seen.append(req.url.path)
        if req.url.path == "/oauth2/tokenP":
            return httpx.Response(200, json={"access_token": "tok", "expires_in": 86400})
        assert req.headers["authorization"] == "Bearer tok"
        if req.url.path.endswith("investor-trend-estimate"):
            assert req.headers["tr_id"] == "HHPTJ04160200"
            return httpx.Response(200, json={"rt_cd": "0", "output2": [
                {"bsop_hour_gb": "1", "frgn_fake_ntby_qty": "1000", "orgn_fake_ntby_qty": "0", "sum_fake_ntby_qty": "1000"},
                {"bsop_hour_gb": "3", "frgn_fake_ntby_qty": "-2500", "orgn_fake_ntby_qty": "800", "sum_fake_ntby_qty": "-1700"}]})
        if req.url.path.endswith("inquire-investor"):
            assert req.headers["tr_id"] == "FHKST01010900" and req.url.params["FID_COND_MRKT_DIV_CODE"] == "J"
            return httpx.Response(200, json={"rt_cd": "0", "output": [
                {"stck_bsop_date": "20261123", "frgn_ntby_qty": "500", "orgn_ntby_qty": "-10", "prsn_ntby_qty": "-490"}]})
        return httpx.Response(404)
    p = _kis_provider(monkeypatch, handler)
    now = datetime(2026, 11, 24, 11, 30, tzinfo=KST)
    r = p.fetch_estimate("005930", date(2026, 11, 24), now)
    assert r.ok and {(x["investor_type"], x["net_qty"]) for x in r.data} == {("foreign", -2500), ("institution", 800)}
    assert all(x["is_provisional"] and x["scope"] == "KIS_ESTIMATE" for x in r.data)
    assert all(validate_flow_record(x, "005930", date(2026, 11, 24)) is None for x in r.data)
    # 확정: 오늘 행이 없으면(장중) 미발표 — 전일(11/23) 자료로 대체하지 않음
    r2 = p.fetch_confirmed("005930", date(2026, 11, 24), now)
    assert r2.status.value == "not_published"
    r3 = p.fetch_confirmed("005930", date(2026, 11, 23), now)
    assert r3.ok and not any(x["is_provisional"] for x in r3.data) and r3.data[0]["scope"] == "KRX_REGULAR"
    assert seen.count("/oauth2/tokenP") == 1  # 토큰은 한 번만


def test_kis_blocks_order_endpoints(monkeypatch):
    import httpx
    import pytest
    p = _kis_provider(monkeypatch, lambda req: httpx.Response(200, json={}))
    with pytest.raises(PermissionError):
        p._url("/uapi/domestic-stock/v1/trading/order-cash")


def test_kis_error_and_unconfigured(monkeypatch):
    from datetime import date, datetime

    import httpx

    from app.providers.flows import get_flow_provider
    from app.timeutil import KST

    def handler(req):
        if req.url.path == "/oauth2/tokenP":
            return httpx.Response(200, json={"access_token": "tok"})
        return httpx.Response(200, json={"rt_cd": "1", "msg1": "기간이 만료된 token 입니다."})
    p = _kis_provider(monkeypatch, handler)
    r = p.fetch_estimate("005930", date(2026, 11, 24), datetime(2026, 11, 24, 10, tzinfo=KST))
    assert r.status.value == "auth_failed"
    monkeypatch.delenv("KIS_APP_KEY")
    assert get_flow_provider().name == "flows-unconfigured"


def test_krx_retries_on_timeout(monkeypatch):
    from datetime import date

    import httpx

    from app.providers.base import HttpClient
    from app.providers.krx import KrxDailyProvider
    calls = {"n": 0}

    def handler(req):
        calls["n"] += 1
        if calls["n"] < 3:
            raise httpx.ReadTimeout("slow", request=req)
        return httpx.Response(200, json={"OutBlock_1": []})
    monkeypatch.setattr("time.sleep", lambda s: None)
    p = KrxDailyProvider(http=HttpClient(transport=httpx.MockTransport(handler)), api_key="k")
    r = p.stock_daily("KOSPI", date(2026, 12, 11))
    assert calls["n"] == 3 and r.status.value == "empty"
    assert KrxDailyProvider(api_key="k").http._timeout >= 45


ETF_ROW = {"BAS_DD": "20261124", "ISU_CD": "069500", "ISU_NM": "테스트200", "TDD_CLSPRC": "35,000",
           "NAV": "35,012.34", "IDX_IND_NM": "코스피 200", "OBJ_STKPRC_IDX": "450.12", "ACC_TRDVOL": "1,000",
           "ACC_TRDVAL": "35,000,000", "MKTCAP": "7,000,000,000", "INVSTASST_NETASST_TOTAMT": "7,002,468,000",
           "LIST_SHRS": "200,000"}


def test_krx_etf_daily_parses_nav_index_and_net_assets(mock_http):
    seen = {}

    def handler(r):
        seen["path"] = r.url.path
        bad_nav = {**ETF_ROW, "ISU_CD": "102110", "NAV": "1.2345"}  # 소수 셋째 자리 이상 → 추측하지 않고 버림
        odd_idx = {**ETF_ROW, "ISU_CD": "229200", "OBJ_STKPRC_IDX": "-"}
        wrong_day = {**ETF_ROW, "ISU_CD": "114800", "BAS_DD": "20261123"}
        return json_response({"OutBlock_1": [ETF_ROW, bad_nav, odd_idx, wrong_day]})
    res = KrxDailyProvider(http=mock_http(handler), api_key="k").etf_daily(D)
    assert seen["path"].endswith("/etp/etf_bydd_trd")
    assert res.status == PStatus.OK and [r.code for r in res.data] == ["069500", "229200"]
    row = res.data[0]
    assert (row.close, row.nav_x100, row.index_value_x100) == (35000, 3501234, 45012)
    assert row.net_assets == 7_002_468_000 and row.listed_shares == 200_000 and row.index_name == "코스피 200"
    assert res.data[1].index_value_x100 is None and "2건" in res.detail


def test_krx_etf_daily_missing_fields_and_errors(mock_http):
    no_nav = {k: v for k, v in ETF_ROW.items() if k != "NAV"}
    res = KrxDailyProvider(http=mock_http(lambda r: json_response({"OutBlock_1": [no_nav]})), api_key="k").etf_daily(D)
    assert res.status == PStatus.INVALID and "NAV" in res.detail
    assert KrxDailyProvider(http=mock_http(lambda r: httpx.Response(401)), api_key="k").etf_daily(D).status \
        == PStatus.AUTH_FAILED
    assert KrxDailyProvider(api_key="").etf_daily(D).status == PStatus.NOT_CONFIGURED


def test_etf_probe_failure_logs_status_without_storing(calendar_2026, monkeypatch):
    from app import jobs
    from app.models import EtfDailyPrice, FetchLog, OfficialPrice
    from app.providers import krx
    from app.providers.base import ProviderResult
    monkeypatch.delenv("KRX_API_KEY", raising=False)
    assert jobs.probe_etf_daily(calendar_2026, D)["result"] == "skipped"
    monkeypatch.setenv("KRX_API_KEY", "k")
    calls = []

    def fake(self, d):
        calls.append(d)
        return ProviderResult(PStatus.AUTH_FAILED, detail="서비스 미신청")
    monkeypatch.setattr(krx.KrxDailyProvider, "etf_daily", fake)
    out = jobs.probe_etf_daily(calendar_2026, D)
    assert out["result"] == "auth_failed" and out["date"] == "2026-11-23" and calls == [date(2026, 11, 23)]
    log = calendar_2026.query(FetchLog).filter_by(operation="etf_daily").one()
    assert log.provider == "krx" and log.status == "auth_failed"
    assert calendar_2026.query(OfficialPrice).count() == 0 and calendar_2026.query(EtfDailyPrice).count() == 0

    def boom(self, d):
        raise RuntimeError("x")
    monkeypatch.setattr(krx.KrxDailyProvider, "etf_daily", boom)
    assert jobs.probe_etf_daily(calendar_2026, D)["result"] == "error"


def _etf_row(code, net_assets, day=D, close=10_000, nav="10,001.50"):
    from app.providers.krx import EtfDailyRow
    raw = {**ETF_ROW, "ISU_CD": code, "BAS_DD": day.strftime("%Y%m%d"), "TDD_CLSPRC": str(close), "NAV": nav,
           "INVSTASST_NETASST_TOTAMT": str(net_assets)}
    nav_x100 = int(nav.replace(",", "").replace(".", ""))
    return EtfDailyRow(code=code, name=f"ETF{code}", trading_date=day, close=close, nav_x100=nav_x100,
                       index_name="코스피 200", index_value_x100=45012, volume=1000, trading_value=10_000_000,
                       market_cap=None, net_assets=net_assets, listed_shares=100, raw=raw)


def test_save_etf_daily_keeps_top_n_and_tracked_append_only(calendar_2026):
    from app.models import EtfDailyPrice
    from app.services.market_data import save_etf_daily
    db = calendar_2026
    d1, d2 = date(2026, 11, 23), date(2026, 11, 24)
    day1 = [_etf_row("AAA001", 900, d1), _etf_row("BBB002", 800, d1), _etf_row("CCC003", 100, d1),
            _etf_row("DDD004", None, d1)]
    out = save_etf_daily(db, day1, "krx", "https://x", top_n=2)
    assert out == {"created": 2, "duplicate": 0, "corrected": 0, "skipped": 2}
    # 다음 날 BBB002가 순위 밖으로 밀려도 이미 기록 중이라 계속 저장(계산이 끊기지 않게)
    day2 = [_etf_row("AAA001", 900, d2), _etf_row("BBB002", 50, d2), _etf_row("CCC003", 950, d2)]
    assert save_etf_daily(db, day2, "krx", "https://x", top_n=2)["created"] == 3
    # 같은 내용은 다시 쓰지 않고, 바뀐 값(정정)은 새 행으로 이전 행과 연결
    assert save_etf_daily(db, day2[:1], "krx", "https://x", top_n=2)["duplicate"] == 1
    fixed = _etf_row("AAA001", 900, d2, nav="10,002.00")
    assert save_etf_daily(db, [fixed], "krx", "https://x", top_n=2)["corrected"] == 1
    rows = db.query(EtfDailyPrice).filter_by(code="AAA001", trading_date=d2).order_by(EtfDailyPrice.id).all()
    assert len(rows) == 2 and rows[1].supersedes_id == rows[0].id and rows[1].nav_x100 == 1000200
    assert rows[0].nav_x100 == 1000150  # 이전 값은 그대로
    assert db.query(EtfDailyPrice).filter_by(code="DDD004").count() == 0


def test_save_etf_daily_keeps_researched_etf_outside_top_n(calendar_2026):
    from datetime import datetime
    from app.models import EtfDailyPrice, EtfResearchVersion
    from app.services.market_data import save_etf_daily
    db = calendar_2026
    d = date(2026, 11, 23)
    # 순위 밖(순자산 작음) ETF라도 검증 판이 제출돼 있으면 그날부터 저장한다(관찰 보류 판도 포함)
    db.add(EtfResearchVersion(code="CCC003", checked_at=datetime(2026, 11, 23), items={}, status="관찰 보류",
                              created_by="AI(Claude)"))
    db.flush()
    rows = [_etf_row("AAA001", 900, d), _etf_row("BBB002", 800, d), _etf_row("CCC003", 100, d),
            _etf_row("DDD004", 50, d)]
    out = save_etf_daily(db, rows, "krx", "https://x", top_n=1)
    assert out == {"created": 2, "duplicate": 0, "corrected": 0, "skipped": 2}
    assert {r.code for r in db.query(EtfDailyPrice).all()} == {"AAA001", "CCC003"}


def test_etf_probe_saves_rows_on_success(calendar_2026, monkeypatch):
    from app import jobs
    from app.models import EtfDailyPrice, FetchLog
    from app.providers import krx
    from app.providers.base import ProviderResult
    monkeypatch.setenv("KRX_API_KEY", "k")
    d = date(2026, 11, 23)
    monkeypatch.setattr(krx.KrxDailyProvider, "etf_daily",
                        lambda self, day: ProviderResult(PStatus.OK, data=[_etf_row("069500", 10**12, d)],
                                                         url="https://x", raw_text="{}"))
    out = jobs.probe_etf_daily(calendar_2026, D)
    assert out["result"] == "ok" and out["rows"] == 1 and out["saved"]["created"] == 1
    row = calendar_2026.query(EtfDailyPrice).one()
    assert (row.code, row.trading_date, row.close) == ("069500", d, 10_000)
    log = calendar_2026.query(FetchLog).filter_by(operation="etf_daily").one()
    assert log.status == "ok" and log.raw_sha256


def test_etf_backfill_fills_past_trading_days_only_for_tracked_codes(calendar_2026, monkeypatch):
    from app import jobs
    from app.models import EtfDailyPrice, FetchLog
    from app.providers import krx
    from app.providers.base import ProviderResult
    from app.services.market_data import save_etf_daily
    db = calendar_2026
    day = date(2026, 12, 3)  # 직전 거래일 12/2. 바닥(11/26) 이후 지난 거래일: 11/26·27·30, 12/1
    monkeypatch.delenv("KRX_API_KEY", raising=False)
    assert jobs.backfill_etf_daily(db, day)["result"] == "skipped"
    monkeypatch.setenv("KRX_API_KEY", "k")
    assert "기록 중인 ETF 없음" in jobs.backfill_etf_daily(db, day)["reason"]
    save_etf_daily(db, [_etf_row("069500", 10**12, date(2026, 12, 2))], "krx", "https://x")
    db.commit()
    assert jobs.etf_backfill_missing(db, day) == [date(2026, 12, 1), date(2026, 11, 30), date(2026, 11, 27),
                                                  date(2026, 11, 26)]
    calls = []

    def fake(self, d):
        calls.append(d)
        if d == date(2026, 11, 27):
            return ProviderResult(PStatus.NETWORK_ERROR, detail="timeout")
        # 기록 중이 아닌 ETF(순자산이 더 커도)는 지난 날짜에서 새로 늘리지 않는다
        return ProviderResult(PStatus.OK, data=[_etf_row("069500", 10**12, d), _etf_row("NEW001", 10**13, d)],
                              url="https://x", raw_text="{}")
    monkeypatch.setattr(krx.KrxDailyProvider, "etf_daily", fake)
    out = jobs.backfill_etf_daily(db, day)
    assert calls == [date(2026, 12, 1), date(2026, 11, 30), date(2026, 11, 27)]  # 연결 문제에서 멈춤
    assert [x["result"] for x in out["days"]] == ["ok", "ok", "network_error"] and out["remaining"] == 2
    assert {r.code for r in db.query(EtfDailyPrice).all()} == {"069500"}
    assert db.query(FetchLog).filter_by(operation="etf_backfill:2026-11-27", status="network_error").count() == 1
    calls.clear()
    monkeypatch.setattr(krx.KrxDailyProvider, "etf_daily",
                        lambda self, d: calls.append(d) or ProviderResult(PStatus.EMPTY, data=[], url="https://x"))
    out = jobs.backfill_etf_daily(db, day)
    assert calls == [date(2026, 11, 27), date(2026, 11, 26)] and "휴장일" in out["days"][0]["note"]
    # 빈 응답도 한 번 받아 본 날은 다시 묻지 않고, 바닥(11/26) 앞 날짜(11/25)로는 가지 않는다
    assert jobs.etf_backfill_missing(db, day) == []
    assert jobs.backfill_etf_daily(db, day)["reason"] == "채울 날짜 없음"


def test_etf_backfill_slot_after_pre_brief_while_days_missing(calendar_2026, monkeypatch):
    from datetime import datetime

    from app import jobs
    from app.models import JobRun
    from app.services.market_data import mark_full_day, save_etf_daily
    from app.timeutil import KST
    from tests.conftest import add_instrument, add_price
    db = calendar_2026
    at = datetime(2026, 12, 3, 11, 5, tzinfo=KST)
    names = lambda: [s for s, _ in jobs.due_slots(db, at)]  # noqa: E731
    monkeypatch.setenv("KRX_API_KEY", "k")
    save_etf_daily(db, [_etf_row("069500", 10**12, date(2026, 12, 2))], "krx", "https://x")
    add_instrument(db, "IDX:KOSPI", "코스피", market="INDEX")
    add_price(db, "IDX:KOSPI", date(2026, 12, 2), 250_000, scale=100)
    mark_full_day(db, date(2026, 12, 2))
    db.commit()
    assert "etf_backfill" not in names()  # 개장 전 작업이 아직 안 돌았음
    db.add(JobRun(job_name="pre_brief", slot_key="2026-12-03", status="succeeded", attempts=1))
    db.commit()
    assert ("etf_backfill", "2026-12-03T11:00") in jobs.due_slots(db, at)
    monkeypatch.delenv("KRX_API_KEY", raising=False)
    assert "etf_backfill" not in names()
