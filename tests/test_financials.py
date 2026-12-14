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
