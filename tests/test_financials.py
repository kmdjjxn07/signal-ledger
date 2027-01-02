"""DART 주요계정 공개 파일과 인용 대조(가짜 응답)."""
import json
from datetime import date

from app.models import Instrument
from app.providers.base import ProviderResult, PStatus
from app.providers.dart import DartProvider, key_accounts_url, render_lines
from tests.conftest import add_instrument

ROWS = [
    {"rcept_no": "20261114000321", "corp_code": "00126380", "fs_div": "CFS", "fs_nm": "연결재무제표",
     "account_nm": "매출액", "thstrm_nm": "제 58 기 3분기", "thstrm_amount": "86,061,747,000,000",
     "thstrm_add_amount": "240,000,000,000,000", "frmtrm_nm": "제 57 기 3분기", "frmtrm_amount": "79,099,000,000,000"},
    {"rcept_no": "20261114000321", "corp_code": "00126380", "fs_div": "OFS", "fs_nm": "재무제표",
     "account_nm": "매출액", "thstrm_nm": "제 58 기 3분기", "thstrm_amount": "60,000,000,000,000"},
]


class FakeDart:
    api_key = "k"

    def __init__(self):
        self.calls = []

    def key_accounts(self, corp, year, reprt):
        self.calls.append((year, reprt))
        if (year, reprt) in ((2026, "11014"), (2025, "11011")):
            return ProviderResult(PStatus.OK, data=ROWS, url=key_accounts_url(corp, year, reprt))
        return ProviderResult(PStatus.EMPTY, detail="013")


def test_render_lines_formats_amounts():
    lines = render_lines(ROWS)
    assert "[연결재무제표] 매출액 제 58 기 3분기: 86,061,747,000,000원" in lines
    assert "[연결재무제표] 매출액 제 58 기 3분기 누적: 240,000,000,000,000원" in lines
    assert not any("None" in x for x in lines)


def test_build_and_write_financials(calendar_2026, tmp_path):
    from app.services.financials import build_financials, write_financials
    db = calendar_2026
    add_instrument(db, "005930", "삼성전자")
    db.get(Instrument, "005930").corp_code = "00126380"
    fake = FakeDart()
    data = build_financials(db, "005930", date(2026, 12, 14), fake)
    assert data["status"] == "ok"
    assert [r["report"] for r in data["reports"]] == ["2026 3분기보고서", "2025 사업보고서"]
    r0 = data["reports"][0]
    assert r0["fs"] == "연결재무제표" and r0["filed_date"] == "2026-11-14"
    assert all("[연결재무제표]" in x for x in r0["lines"])  # 연결이 있으면 연결만
    assert "crtfc_key" not in json.dumps(data)              # 공개 파일에 인증키 없음
    assert fake.calls[:1] == [(2026, "11014")]
    out = write_financials(db, ["005930", "000000"], tmp_path, date(2026, 12, 14), provider=FakeDart())
    assert out["updated"]["005930"] == "ok" and out["updated"]["000000"] == "no_corp_code"
    assert (tmp_path / "005930.json").exists()
    again = write_financials(db, ["005930"], tmp_path, date(2026, 12, 15), provider=FakeDart())
    assert again["fresh"] == 1 and again["updated"] == {}    # 7일 안에는 다시 받지 않음


def test_quote_check_against_dart_api_source(monkeypatch):
    from app.providers import quotecheck
    monkeypatch.setattr(DartProvider, "key_accounts", lambda self, c, y, r: ProviderResult(PStatus.OK, data=ROWS))
    checker = quotecheck.QuoteChecker()
    url = key_accounts_url("00126380", 2026, "11014")
    assert checker.check(url, "[연결재무제표] 매출액 제 58 기 3분기: 86,061,747,000,000원") == "verified"
    assert checker.check(url, "[연결재무제표] 매출액 제 58 기 3분기: 99,061,747,000,000원") == "mismatch"


def test_preferred_share_uses_common_corp_code(db, monkeypatch):
    """우선주는 DART 목록에 없으므로 이름이 맞을 때만 보통주 회사 고유번호로 연결(공시 감시용)."""
    from app.services.market_data import preferred_parent, sync_dart_corp_codes
    mapping = {"005930": {"corp_code": "00126380", "corp_name": "삼성전자"},
               "005380": {"corp_code": "00164742", "corp_name": "현대자동차"}}
    add_instrument(db, "005930", "삼성전자")
    add_instrument(db, "005935", "삼성전자우")
    add_instrument(db, "005380", "현대차")
    add_instrument(db, "005385", "현대차우")      # DART 이름과 다르지만 보통주 종목명으로 확인
    add_instrument(db, "005387", "다른회사2우B")  # 이름이 안 맞으면 연결 안 함
    add_instrument(db, "123450", "보통주없음")
    assert preferred_parent("005930", "삼성전자", mapping, {}) is None  # 보통주는 대상 아님

    class Fake:
        def corp_codes(self):
            return ProviderResult(PStatus.OK, data=mapping)
    monkeypatch.setattr("app.providers.dart.DartProvider", Fake)
    n, err = sync_dart_corp_codes(db, "test")
    assert err is None and n == 4
    got = {c: db.get(Instrument, c).corp_code for c in ("005930", "005935", "005380", "005385", "005387", "123450")}
    assert got == {"005930": "00126380", "005935": "00126380", "005380": "00164742", "005385": "00164742",
                   "005387": None, "123450": None}


class TimeoutDart:
    """모든 호출이 시간 초과인 DART(2026-12-22 16:00 실제 상황)."""
    api_key = "k"

    def __init__(self):
        self.calls = 0

    def key_accounts(self, corp, year, reprt):
        self.calls += 1
        return ProviderResult(PStatus.NETWORK_ERROR, detail="시간 초과")

    def disclosures(self, corp, start, end):
        self.calls += 1
        return ProviderResult(PStatus.NETWORK_ERROR, detail="시간 초과")


def test_dart_timeouts_stop_early(calendar_2026, tmp_path):
    """DART가 연달아 시간 초과면 같은 실행의 나머지 호출은 건너뛴다(부르지 않은 건 fetch_logs에 안 남김)."""
    from sqlalchemy import func, select
    from app.models import FetchLog
    from app.services.alerts import dart_watch
    from app.services.financials import write_financials
    db = calendar_2026
    codes = []
    for i in range(6):
        code = f"10000{i}"
        add_instrument(db, code, f"회사{i}")
        db.get(Instrument, code).corp_code = f"0000000{i}"
        codes.append(code)
    fake = TimeoutDart()
    out = dart_watch(db, codes, date(2026, 12, 22), provider=fake)
    assert fake.calls == 2 and out["checked"] == 2
    assert out["skipped_network"] == codes[2:]
    assert db.scalar(select(func.count()).select_from(FetchLog)) == 2
    fake = TimeoutDart()
    res = write_financials(db, codes, tmp_path, date(2026, 12, 22), provider=fake)
    assert fake.calls == 1 and res["updated"] == {codes[0]: "error"}


class EmptyDart:
    api_key = "k"

    def __init__(self, status=PStatus.EMPTY):
        self.calls = 0
        self.status = status

    def key_accounts(self, corp, year, reprt):
        self.calls += 1
        return ProviderResult(self.status, detail="013" if self.status == PStatus.EMPTY else "시간 초과")


def test_empty_financials_asked_once_a_day(calendar_2026, tmp_path):
    """DART에 정기보고서가 없는 종목(신규 상장 등)은 30분마다 같은 질문을 되풀이하지 않고 하루 한 번만 다시 묻는다."""
    from datetime import datetime, timedelta, timezone
    from app.models import FetchLog
    from app.services.financials import write_financials
    db = calendar_2026
    add_instrument(db, "480200", "새회사")
    db.get(Instrument, "480200").corp_code = "01234567"
    today = (datetime.now(timezone.utc) + timedelta(hours=9)).date()  # 기록 시각(UTC)과 같은 한국 날짜
    fake = EmptyDart()
    first = write_financials(db, ["480200"], tmp_path, today, provider=fake)
    assert first["updated"] == {"480200": "empty"} and fake.calls == 5
    again = write_financials(db, ["480200"], tmp_path, today, provider=fake)
    assert fake.calls == 5 and again["updated"] == {} and again["empty_today"] == ["480200"]
    tomorrow = write_financials(db, ["480200"], tmp_path, today + timedelta(days=1), provider=fake)
    assert fake.calls == 10 and tomorrow["updated"] == {"480200": "empty"}
    # 시간 초과가 섞인 날은 다음 실행에서 다시 묻는다
    db.query(FetchLog).delete()
    timeout = EmptyDart(PStatus.NETWORK_ERROR)
    write_financials(db, ["480200"], tmp_path, today, provider=timeout)
    write_financials(db, ["480200"], tmp_path, today, provider=timeout)
    assert timeout.calls == 2


def test_report_candidates_only_reports_that_can_exist():
    """해가 바뀐 1월에 아직 있을 수 없는 새해 보고서·나오기 전인 사업보고서를 묻지 않는다(2027-01-01 발견)."""
    from app.services.financials import report_candidates
    # 연중에는 예전과 같은 순서
    assert report_candidates(date(2026, 12, 14)) == [
        (2026, "11014"), (2026, "11012"), (2026, "11013"), (2025, "11011"), (2025, "11014"), (2025, "11012")]
    # 1월 1일: 작년 3분기부터(작년 사업보고서는 아직 없음)
    jan = report_candidates(date(2027, 1, 1))
    assert jan[0] == (2026, "11014") and (2025, "11011") in jan
    assert all(y <= 2026 for y, _ in jan) and (2026, "11011") not in jan
    # 2월 중순부터는 작년 사업보고서를 먼저 확인
    assert report_candidates(date(2027, 2, 20))[0] == (2026, "11011")
    # 4월 초: 1분기 보고서는 아직 없음
    assert (2027, "11013") not in report_candidates(date(2027, 4, 5))


def test_build_financials_in_january_keeps_previous_annual(calendar_2026):
    """1월에도 최신 3분기 + 직전 사업보고서 두 개를 받는다(새해 빈 질문으로 한도를 쓰지 않음)."""
    from app.services.financials import build_financials
    db = calendar_2026
    add_instrument(db, "005930", "삼성전자")
    db.get(Instrument, "005930").corp_code = "00126380"
    fake = FakeDart()
    data = build_financials(db, "005930", date(2027, 1, 1), fake)
    assert [r["report"] for r in data["reports"]] == ["2026 3분기보고서", "2025 사업보고서"]
    assert fake.calls[0] == (2026, "11014")
    assert all(y <= 2026 for y, _ in fake.calls)
