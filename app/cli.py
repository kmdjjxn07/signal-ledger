"""
관리 명령.

    python -m app.cli init-db                 DB 생성/마이그레이션(alembic upgrade head)
    python -m app.cli create-owner            소유자 계정 생성(비밀번호는 화면에 표시되지 않게 입력)
    python -m app.cli set-password <아이디>
    python -m app.cli probe-naver 005930      네이버 원본 응답 필드 확인(키 없음, 이용조건 확인 후 사용)
    python -m app.cli probe-krx --date 2026-11-20   KRX 응답 구조 확인(키 값은 출력하지 않음)
    python -m app.cli probe-kis --code 005930       KIS 수급(가집계·확정) 응답 확인
    python -m app.cli probe-dart              DART 키·매핑 확인
    python -m app.cli kakao-setup             카카오톡 '나에게 보내기' 알림 처음 연결(리프레시 토큰 발급)
    python -m app.cli run-job close           예약 작업 수동 실행
    python -m app.cli export out.json         호환 JSON 내보내기
    python -m app.cli backup | verify-backup <파일> | restore <파일>
"""
from __future__ import annotations

import argparse
import getpass
import json
import sys
from datetime import date, datetime

from app.timeutil import KST


def _init_db() -> None:
    from alembic import command
    from alembic.config import Config

    from app.config import ROOT, get_settings
    url = get_settings().database_url
    if url.startswith("sqlite:///"):
        from pathlib import Path
        Path(url.split("///", 1)[1]).parent.mkdir(parents=True, exist_ok=True)  # 새 설치: data 폴더 생성
    cfg = Config(str(ROOT / "alembic.ini"))
    cfg.set_main_option("script_location", str(ROOT / "migrations"))
    cfg.set_main_option("sqlalchemy.url", get_settings().database_url)
    command.upgrade(cfg, "head")
    print("DB 준비 완료:", get_settings().database_url.split("///")[-1] if "sqlite" in get_settings().database_url
          else "PostgreSQL")


def _kakao_setup() -> int:
    """브라우저로 카카오 로그인·동의 → 주소창의 code를 붙여넣기 → 토큰 교환 → 시험 메시지 → 리프레시 토큰 안내."""
    from urllib.parse import parse_qs, urlencode, urlparse

    from app.config import get_settings
    from app.providers import kakao
    s = get_settings()
    if not s.kakao_rest_api_key:
        print(".env에 KAKAO_REST_API_KEY=(카카오 개발자 앱의 REST API 키)를 먼저 넣으세요.")
        return 1
    url = kakao.AUTHORIZE_URL + "?" + urlencode({"client_id": s.kakao_rest_api_key, "redirect_uri": s.kakao_redirect_uri,
                                                  "response_type": "code", "scope": "talk_message"})
    print("1) 아래 주소를 브라우저에 붙여넣어 열고, 카카오 로그인 후 '카카오톡 메시지 전송'에 동의하세요.\n")
    print("   " + url + "\n")
    print(f"2) 동의하면 {s.kakao_redirect_uri} 로 이동합니다. 그때 주소창의 전체 주소(…?code=…)를 복사해 아래에 붙여넣으세요.")
    raw = input("주소: ").strip()
    code = parse_qs(urlparse(raw).query).get("code", [raw if "=" not in raw and "/" not in raw else ""])[0]
    if not code:
        print("주소에서 code를 찾지 못했습니다. ?code= 가 들어 있는 주소 전체를 붙여넣으세요.")
        return 1
    try:
        tok = kakao.exchange_code(code)
    except kakao.KakaoError as e:
        print(f"토큰 발급 실패: {e}. 인가 코드는 한 번만·몇 분 안에만 쓸 수 있으니 1)부터 다시 하세요. "
              "KOE 오류면 리다이렉트 URI·동의항목 설정을 확인하세요.")
        return 1
    import httpx
    obj = {"object_type": "text", "text": "[시그널 원장] 카카오톡 알림 연결 시험입니다.",
           "link": {"web_url": s.kakao_redirect_uri, "mobile_web_url": s.kakao_redirect_uri}}
    r = httpx.post(kakao.SEND_URL, data={"template_object": json.dumps(obj, ensure_ascii=False)},
                   headers={"Authorization": f"Bearer {tok['access_token']}"}, timeout=15)
    print("3) 시험 메시지:", "보냄 — 카카오톡 '나와의 채팅'을 확인하세요." if r.status_code == 200 else f"실패(HTTP {r.status_code})")
    print("\n4) 아래 리프레시 토큰을 GitHub 저장소 Settings → Secrets and variables → Actions 에")
    print("   이름 KAKAO_REFRESH_TOKEN 으로 넣으세요. (채팅 등 다른 곳에 붙여넣지 마세요)\n")
    print("   " + tok.get("refresh_token", "(없음 — 설정을 확인하세요)") + "\n")
    print("   KAKAO_REST_API_KEY(그리고 클라이언트 시크릿을 켰다면 KAKAO_CLIENT_SECRET)도 같은 곳에 넣으세요.")
    return 0


def main(argv: list[str] | None = None) -> int:  # noqa: PLR0911, PLR0912
    p = argparse.ArgumentParser(prog="python -m app.cli")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("init-db")
    co = sub.add_parser("create-owner")
    co.add_argument("--username")
    sp = sub.add_parser("set-password")
    sp.add_argument("username")
    pn = sub.add_parser("probe-naver")
    pn.add_argument("code")
    pk = sub.add_parser("probe-krx")
    pk.add_argument("--date", required=True)
    sub.add_parser("probe-dart")
    sub.add_parser("kakao-setup")
    pks = sub.add_parser("probe-kis")
    pks.add_argument("--code", default="005930")
    rj = sub.add_parser("run-job")
    rj.add_argument("name")
    ex = sub.add_parser("export")
    ex.add_argument("path")
    sub.add_parser("backup")
    vb = sub.add_parser("verify-backup")
    vb.add_argument("path")
    rs = sub.add_parser("restore")
    rs.add_argument("path")
    args = p.parse_args(argv)

    if args.cmd == "kakao-setup":
        return _kakao_setup()

    if args.cmd == "init-db":
        _init_db()
        return 0

    from app.db import session_scope

    if args.cmd == "create-owner":
        from app.security import create_owner
        username = args.username or input("소유자 아이디: ").strip()
        pw = getpass.getpass("비밀번호(10자 이상, 입력이 보이지 않음): ")
        if pw != getpass.getpass("비밀번호 확인: "):
            print("비밀번호가 일치하지 않습니다.")
            return 1
        try:
            with session_scope() as db:
                create_owner(db, username, pw)
        except ValueError as e:
            print(e)
            return 1
        print(f"소유자 '{username}' 계정을 만들었습니다.")
        return 0

    if args.cmd == "set-password":
        from app.security import set_password
        pw = getpass.getpass("새 비밀번호: ")
        with session_scope() as db:
            set_password(db, args.username, pw)
        print("비밀번호를 바꿨고 기존 로그인 세션을 모두 끊었습니다.")
        return 0

    if args.cmd == "probe-naver":
        from app.providers.naver import NaverQuoteProvider, validate_quote
        from app.services.settings_store import get_setting
        res = NaverQuoteProvider(enabled=True).fetch(args.code)
        print("상태:", res.status.value, res.detail, "HTTP", res.http_status)
        if res.ok:
            d = (res.data.get("datas") or [{}])[0]
            print("최상위 필드:", sorted(d.keys()))
            for k in ("itemCode", "code", "closePrice", "localTradedAt", "marketStatus", "marketSessionType",
                      "stockExchangeType", "tradeStopType"):
                print(f"  {k} = {d.get(k)!r}")
            with session_scope() as db:
                rules = get_setting(db, "naver_validation")
            q = validate_quote(args.code, res.data, {**rules, "confirmed_by_owner": True})
            print("현재 규칙으로 판정(확정 여부 제외):", "적격" if q.eligible else f"부적격 — {q.reason}")
            print("※ 확인 후 관리·운영 화면에서 허용값을 확정하세요. 이용조건을 확인한 뒤 NAVER_QUOTE_ENABLED=true로 켭니다.")
        return 0

    if args.cmd == "probe-krx":
        from app.providers.krx import KrxDailyProvider
        d = date.fromisoformat(args.date)
        prov = KrxDailyProvider()
        for market in ("KOSPI", "KOSDAQ"):
            r = prov.index_daily(market, d)
            print(market, "지수:", r.status.value, r.detail, (r.data.close if r.ok else ""))
            r2 = prov.stock_daily(market, d)
            print(market, "종목:", r2.status.value, r2.detail, (len(r2.data) if r2.ok else ""))
            if r2.ok:
                print("  첫 행 원본 필드:", sorted(r2.data[0].raw.keys()))
        r3 = prov.etf_daily(d)
        print("ETF:", r3.status.value, r3.detail, (len(r3.data) if r3.ok else ""))
        if r3.ok:
            print("  첫 행 원본 필드:", sorted(r3.data[0].raw.keys()))
        return 0

    if args.cmd == "probe-kis":
        from datetime import datetime as _dt

        from app.providers.flows import KisFlowProvider
        from app.timeutil import KST
        now = _dt.now(KST)
        prov = KisFlowProvider()
        if not (prov.app_key and prov.app_secret):
            print("KIS_APP_KEY / KIS_APP_SECRET 이 .env에 없습니다.")
            return 1
        r = prov.fetch_estimate(args.code, now.date(), now)
        print("가집계(잠정):", r.status.value, r.detail or "",
              [(x["investor_type"], x["net_qty"], x.get("note")) for x in r.data] if r.ok else "")
        r2 = prov.fetch_confirmed(args.code, now.date(), now)
        print("확정(오늘):", r2.status.value, r2.detail or "",
              [(x["investor_type"], x["net_qty"]) for x in r2.data] if r2.ok else "")
        return 0

    if args.cmd == "probe-dart":
        from app.providers.dart import DartProvider
        r = DartProvider().corp_codes()
        print("DART 매핑:", r.status.value, r.detail, (len(r.data) if r.ok else ""))
        return 0

    if args.cmd == "run-job":
        from app.jobs import JOBS, run_job
        if args.name not in JOBS:
            print("작업 이름:", ", ".join(JOBS))
            return 1
        now = datetime.now(KST)
        run = run_job(args.name, f"cli:{now.isoformat(timespec='seconds')}", now.date(), now)
        print(run.status if run else "잠금 때문에 실행하지 않음", run.summary if run else "", run.error if run else "")
        return 0

    if args.cmd == "export":
        from app.services.portability import export_compat
        with session_scope() as db:
            data = export_compat(db)
        with open(args.path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2, default=str)
        print("내보냄:", args.path)
        return 0

    from app.services import portability
    if args.cmd == "backup":
        info = portability.backup_sqlite("cli")
        print(json.dumps({**info, "verification": portability.verify_backup(info["path"])}, ensure_ascii=False,
                         indent=2, default=str))
        return 0
    if args.cmd == "verify-backup":
        print(json.dumps(portability.verify_backup(args.path), ensure_ascii=False, indent=2, default=str))
        return 0
    if args.cmd == "restore":
        if input("웹서버와 worker를 모두 멈췄습니까? (yes 입력): ").strip() != "yes":
            print("취소했습니다.")
            return 1
        print(json.dumps(portability.restore_sqlite(args.path), ensure_ascii=False, indent=2, default=str))
        return 0
    return 1


if __name__ == "__main__":
    sys.exit(main())
