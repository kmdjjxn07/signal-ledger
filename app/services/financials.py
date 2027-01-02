"""
DART 정기보고서 주요계정(매출액·영업이익·당기순이익·자산·부채·자본) 공개 파일: state/financials/<코드>.json

AI 조사(Claude)가 회사 숫자를 기사 대신 공식 공시에서 바로 읽고 인용하도록 만든다.
- 각 줄(lines)은 app.providers.dart.render_lines로 만든 글자 그대로다. AI가 이 줄을 인용하고 출처 주소로 source_url을
  쓰면, GitHub 실행기가 DART에서 같은 자료를 다시 받아 같은 방식으로 대조한다(인증키는 공개 주소에 넣지 않음).
- filed_date(접수일) 이전에는 그 숫자를 알 수 없었다는 점을 함께 적는다(과거 판단에 소급 사용 금지).
- 연결재무제표가 있으면 연결, 없으면 별도.
"""
from __future__ import annotations

import json
from datetime import date, datetime, timedelta
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import FetchLog, Instrument
from app.providers.base import PStatus
from app.providers.dart import REPORTS, DartProvider, render_lines

REFRESH_DAYS = 7
MAX_CALLS_PER_CODE = 5


# 보고 기간 끝(월, 일)과, 그 뒤 이만큼은 지나야 DART에 올라올 수 있다고 보는 날짜 수.
# 분기·반기 보고서는 보통 기간 끝 뒤 45일 안, 사업보고서는 감사를 거쳐 90일 안(대개 3월)에 나온다.
_PERIOD_END = {"11013": (3, 31), "11012": (6, 30), "11014": (9, 30), "11011": (12, 31)}
_MIN_LAG_DAYS = {"11013": 14, "11012": 14, "11014": 14, "11011": 45}
N_CANDIDATES = 6


def report_candidates(today: date) -> list[tuple[int, str]]:
    """나올 수 있는 보고서를 최근 기간 것부터 6개.

    예전에는 '올해 3분기·반기·1분기, 작년 사업보고서·3분기·반기'로 고정해서, 해가 바뀐 1월에는 아직 있을 수 없는
    새해 보고서 3개와 나오기 전인 작년 사업보고서부터 묻느라 종목당 5번 한도를 다 쓰고 작년 3분기 하나만 받았다
    (직전 사업보고서가 빠짐). 이제 기간이 끝나고 일정 기간이 지난 보고서만 묻는다.
    """
    out = []
    for y in range(today.year, today.year - 3, -1):
        for reprt in ("11011", "11014", "11012", "11013"):  # 같은 해 안에서 기간 끝이 늦은 순
            m, d = _PERIOD_END[reprt]
            if date(y, m, d) + timedelta(days=_MIN_LAG_DAYS[reprt]) <= today:
                out.append((y, reprt))
    return out[:N_CANDIDATES]


def _pick_rows(rows: list[dict]) -> tuple[str, list[dict]]:
    cfs = [r for r in rows if r.get("fs_div") == "CFS"]
    if cfs:
        return "연결재무제표", cfs
    return "재무제표(별도)", [r for r in rows if r.get("fs_div") in ("OFS", None, "")] or rows


def _report_entry(year: int, reprt: str, rows: list[dict], url: str) -> dict:
    fs, chosen = _pick_rows(rows)
    rcept = next((r.get("rcept_no") for r in chosen if r.get("rcept_no")), None)
    filed = f"{rcept[:4]}-{rcept[4:6]}-{rcept[6:8]}" if rcept and len(rcept) >= 8 else None
    return {"report": f"{year} {REPORTS[reprt]}", "bsns_year": year, "reprt_code": reprt, "filed_date": filed,
            "rcept_no": rcept, "fs": fs, "source_url": url,
            "dart_url": f"https://dart.fss.or.kr/dsaf001/main.do?rcpNo={rcept}" if rcept else None,
            "lines": render_lines(chosen)}


def build_financials(db: Session, code: str, today: date, provider: DartProvider | None = None) -> dict:
    """{"status": ok/no_corp_code/empty/error, ...}. 가장 최근 보고서 + (그게 사업보고서가 아니면) 직전 사업보고서."""
    from app.services.market_data import log_fetch
    inst = db.get(Instrument, code)
    if inst is None or inst.is_etf or not inst.corp_code:
        return {"status": "no_corp_code"}
    prov = provider or DartProvider()
    reports, calls, latest_found, errors = [], 0, False, []
    for year, reprt in report_candidates(today):
        if calls >= MAX_CALLS_PER_CODE:
            break
        if latest_found and reprt != "11011":
            continue  # 최신 보고서를 찾은 뒤에는 직전 사업보고서만 더 찾는다
        res = prov.key_accounts(inst.corp_code, year, reprt)
        calls += 1
        log_fetch(db, "dart", f"key_accounts:{code}:{year}:{reprt}", res, record_count=len(res.data or []) if res.ok else 0)
        if res.status == PStatus.EMPTY:
            continue
        if not res.ok:
            errors.append(f"{year}/{reprt}: {res.status.value}")
            if res.status in (PStatus.AUTH_FAILED, PStatus.RATE_LIMITED, PStatus.FORBIDDEN, PStatus.NETWORK_ERROR):
                break  # 네트워크 오류(시간 초과)면 같은 종목의 다른 보고서도 기다려 봐야 시간만 쓴다
            continue
        if not res.data:
            continue
        reports.append(_report_entry(year, reprt, res.data, res.url))
        if latest_found or reprt == "11011":
            break
        latest_found = True
    if not reports:
        return {"status": "error" if errors else "empty", "errors": errors}
    return {"status": "ok", "code": code, "name": inst.name,
            "source": "금융감독원 전자공시(DART) OpenAPI — 단일회사 주요계정",
            "how_to_cite": "근거로 쓸 때: source.add의 url에 해당 보고서의 source_url(등급 A)을 넣고, quote에 lines의 한 줄을 "
                           "글자 그대로 넣는다. filed_date(접수일) 전에는 시장이 이 숫자를 몰랐다.",
            "fetched_on": today.isoformat(), "reports": reports, "errors": errors}


def _fresh(path: Path, today: date) -> bool:
    try:
        old = json.loads(path.read_text(encoding="utf-8"))
        return (today - date.fromisoformat(old["fetched_on"])).days < REFRESH_DAYS
    except (OSError, ValueError, KeyError):
        return False


def _all_empty_today(db: Session, code: str, today: date) -> bool:
    """오늘(한국 날짜) 이 종목 주요계정을 이미 물어봤고 답이 전부 '자료 없음'이었는지.

    신규 상장 등으로 DART에 정기보고서가 아직 없는 종목은 파일이 안 생겨서, 30분마다 같은 질문(종목당 5번)을 되풀이했다.
    자료 없음은 하루에 한 번만 다시 묻는다. 시간 초과·오류가 섞였으면 다음 실행에서 다시 묻는다.
    """
    start = datetime(today.year, today.month, today.day) - timedelta(hours=9)  # 한국 자정(UTC로 저장됨)
    rows = db.scalars(select(FetchLog.status).where(
        FetchLog.provider == "dart", FetchLog.operation.like(f"key_accounts:{code}:%"),
        FetchLog.requested_at >= start, FetchLog.requested_at < start + timedelta(days=1))).all()
    return bool(rows) and all(s == PStatus.EMPTY.value for s in rows)


def write_financials(db: Session, codes: list[str], out_dir: Path, today: date, max_codes: int = 6,
                     provider: DartProvider | None = None) -> dict:
    """새로 받을 필요가 있는 종목만(파일 없음 또는 7일 경과) 실행당 최대 max_codes개 갱신한다.
    오늘 이미 '자료 없음'만 받은 종목은 내일 다시 묻는다(empty_today)."""
    prov = provider or DartProvider()
    if not prov.api_key:
        return {"result": "skipped", "reason": "DART_API_KEY 없음"}
    done, skipped, empty_today = {}, 0, []
    for code in codes:
        path = out_dir / f"{code}.json"
        if _fresh(path, today):
            skipped += 1
            continue
        if _all_empty_today(db, code, today):
            empty_today.append(code)
            continue
        if len(done) >= max_codes:
            break
        data = build_financials(db, code, today, prov)
        done[code] = data["status"]
        if any(e.endswith(PStatus.NETWORK_ERROR.value) for e in data.get("errors", [])):
            break  # DART 연결 문제 — 나머지 종목은 다음 실행에서(파일이 없거나 오래됐으면 다시 받음)
        if data["status"] == "ok":
            out_dir.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    out = {"updated": done, "fresh": skipped}
    if empty_today:
        out["empty_today"] = empty_today
    return out
