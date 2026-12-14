"""
AI 근거 인용 대조.

AI(Claude 예약 작업)가 심층검증 결론마다 "이 출처의 이 문장"을 인용해 제출하면, GitHub 실행기가 그 출처 주소를
직접 열어 인용 문장이 실제로 들어 있는지 확인한다. 원문은 저장·공개하지 않고 대조 결과만 남긴다.

- verified     : 원문을 받아 왔고 인용 문장이 들어 있음
- mismatch     : 원문을 받아 왔는데 인용 문장이 없음(지어낸 인용일 수 있음 → 그 항목은 확인 실패)
- unreachable  : 원문을 받을 수 없음(네트워크·형식·자바스크립트 화면 등). 이것만으로 실패로 보지는 않지만,
                 확인된 항목에는 'verified' 인용이 최소 1개 있어야 한다.
- restricted   : 401/403/429 등 접근 제한. 우회하지 않는다.
"""
from __future__ import annotations

import html
import re
from typing import Callable

import httpx

USER_AGENT = "SignalLedgerQuoteCheck/1.0 (personal research ledger; non-commercial)"
MAX_BYTES = 3 * 1024 * 1024
_TAG_RE = re.compile(r"<(script|style|noscript)\b.*?</\1>|<[^>]+>", re.S | re.I)
_WS_RE = re.compile(r"\s+")
_PUNCT_RE = re.compile(r"[\"'“”‘’`·•… ]")


def normalize(text: str) -> str:
    text = html.unescape(_TAG_RE.sub(" ", text))
    text = _PUNCT_RE.sub("", text)
    return _WS_RE.sub("", text).lower()


def _dart_key_accounts_fetch(url: str) -> tuple[str, str]:
    """DART 주요계정 API 출처: 공개 주소에는 인증키가 없으므로 실행기 환경의 키를 붙여 다시 받고,
    app.providers.dart.render_lines와 같은 글자로 바꿔 대조한다(키·원본 응답은 저장·출력하지 않음)."""
    from urllib.parse import parse_qs, urlparse

    from app.providers.dart import DartProvider, render_lines
    q = parse_qs(urlparse(url).query)
    try:
        corp, year, reprt = q["corp_code"][0], int(q["bsns_year"][0]), q["reprt_code"][0]
    except (KeyError, IndexError, ValueError):
        return "unreachable", ""
    res = DartProvider().key_accounts(corp, year, reprt)
    if not res.ok:
        return "unreachable", ""
    return "ok", "\n".join(render_lines(res.data))


def _default_fetch(url: str) -> tuple[str, str]:
    """(상태, 본문). 상태: ok / restricted / unreachable"""
    if not url.startswith(("https://", "http://")):
        return "unreachable", ""
    if url.startswith("https://opendart.fss.or.kr/api/fnlttSinglAcnt.json?"):
        return _dart_key_accounts_fetch(url)
    try:
        with httpx.Client(timeout=12, follow_redirects=True, headers={"User-Agent": USER_AGENT}) as c:
            r = c.get(url)
    except httpx.HTTPError:
        return "unreachable", ""
    if r.status_code in (401, 403, 407, 429, 451):
        return "restricted", ""
    if r.status_code != 200:
        return "unreachable", ""
    ctype = r.headers.get("content-type", "")
    if not any(t in ctype for t in ("text/html", "text/plain", "application/xhtml", "application/json", "text/xml")):
        return "unreachable", ""  # PDF 등은 대조하지 않음
    body = r.content[:MAX_BYTES]
    return "ok", body.decode(r.encoding or "utf-8", errors="replace")


class QuoteChecker:
    def __init__(self, fetch: Callable[[str], tuple[str, str]] | None = None):
        self._fetch = fetch or _default_fetch
        self._cache: dict[str, tuple[str, str]] = {}

    def check(self, url: str, quote: str) -> str:
        if url not in self._cache:
            status, body = self._fetch(url)
            self._cache[url] = (status, normalize(body) if status == "ok" else "")
        status, norm = self._cache[url]
        if status == "restricted":
            return "restricted"
        if status != "ok" or not norm:
            return "unreachable"
        q = normalize(quote)
        return "verified" if q and q in norm else "mismatch"


_checker_factory: Callable[[], QuoteChecker] = QuoteChecker


def get_checker() -> QuoteChecker:
    return _checker_factory()


def set_checker_factory(factory: Callable[[], QuoteChecker]) -> None:
    """테스트용: 네트워크 없이 대조 결과를 정한다."""
    global _checker_factory
    _checker_factory = factory
