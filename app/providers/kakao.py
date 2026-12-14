"""
카카오톡 '나에게 보내기' 알림 (기본 텍스트 템플릿).

- 허용 주소: kauth.kakao.com(토큰), kapi.kakao.com(나에게 보내기)만. 친구에게 보내기 등 다른 API는 호출하지 않는다.
- 액세스 토큰은 실행마다 리프레시 토큰으로 새로 받는다(저장하지 않음).
- 카카오는 리프레시 토큰 유효기간이 1개월 미만 남으면 새 리프레시 토큰을 주고 이전 것은 만료한다.
  새 토큰은 SL_STATE_KEY로 암호화해 state/kakao_token.enc에 둔다(공개 저장소에는 암호문만).
  GitHub Secret KAKAO_REFRESH_TOKEN을 새로 넣으면(다시 연결) 저장된 토큰 대신 그것을 쓴다.
- 토큰·키는 출력하지 않는다.
"""
from __future__ import annotations

import hashlib
import json
import re
from datetime import date
from pathlib import Path

import httpx

from app.config import get_settings

TOKEN_URL = "https://kauth.kakao.com/oauth/token"
AUTHORIZE_URL = "https://kauth.kakao.com/oauth/authorize"
SEND_URL = "https://kapi.kakao.com/v2/api/talk/memo/default/send"
TEXT_LIMIT = 200  # 기본 텍스트 템플릿 글자 수 한도
MAX_MESSAGES = 6  # 한 실행에서 보내는 최대 메시지 수(넘치면 마지막에 '외 N건')
TOKEN_FILE = "kakao_token.enc"


class KakaoError(Exception):
    pass


def configured() -> bool:
    s = get_settings()
    return bool(s.kakao_rest_api_key and s.kakao_refresh_token)


def _seed(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()[:16]


def _load_stored(state_dir: Path, key: str | None) -> str | None:
    from app.state import decrypt_text
    s = get_settings()
    p = state_dir / TOKEN_FILE
    if not key or not p.exists():
        return None
    try:
        data = json.loads(decrypt_text(p.read_text(encoding="utf-8"), key))
    except Exception:  # noqa: BLE001 - 열쇠가 바뀌었거나 손상되면 Secret의 토큰을 쓴다
        return None
    return data.get("refresh_token") if data.get("seed") == _seed(s.kakao_refresh_token) else None


def _save(state_dir: Path, key: str | None, token: str) -> bool:
    from app.state import encrypt_text
    if not key:
        return False
    text = json.dumps({"refresh_token": token, "seed": _seed(get_settings().kakao_refresh_token),
                       "updated": date.today().isoformat()})
    state_dir.mkdir(parents=True, exist_ok=True)
    (state_dir / TOKEN_FILE).write_text(encrypt_text(text, key), encoding="utf-8", newline="\n")
    return True


def _post(url: str, data: dict, headers: dict | None = None, client: httpx.Client | None = None) -> dict:
    c = client or httpx.Client(timeout=15)
    try:
        r = c.post(url, data=data, headers=headers or {})
    except httpx.HTTPError as e:
        raise KakaoError(f"네트워크 오류: {type(e).__name__}") from None
    try:
        body = r.json()
    except ValueError:
        body = {}
    if r.status_code != 200:
        code = body.get("error_code") or body.get("code") or body.get("error")
        raise KakaoError(f"HTTP {r.status_code} ({code})")
    return body


def exchange_code(code: str, client: httpx.Client | None = None) -> dict:
    """처음 연결: 인가 코드 → 토큰(액세스·리프레시)."""
    s = get_settings()
    data = {"grant_type": "authorization_code", "client_id": s.kakao_rest_api_key,
            "redirect_uri": s.kakao_redirect_uri, "code": code}
    if s.kakao_client_secret:
        data["client_secret"] = s.kakao_client_secret
    return _post(TOKEN_URL, data, client=client)


def access_token(state_dir: Path, key: str | None, client: httpx.Client | None = None) -> tuple[str, bool]:
    """(액세스 토큰, 리프레시 토큰이 새로 바뀌었는지)."""
    s = get_settings()
    refresh = _load_stored(state_dir, key) or s.kakao_refresh_token
    data = {"grant_type": "refresh_token", "client_id": s.kakao_rest_api_key, "refresh_token": refresh}
    if s.kakao_client_secret:
        data["client_secret"] = s.kakao_client_secret
    body = _post(TOKEN_URL, data, client=client)
    rotated = False
    if body.get("refresh_token") and body["refresh_token"] != refresh:
        rotated = _save(state_dir, key, body["refresh_token"])
    if not body.get("access_token"):
        raise KakaoError("액세스 토큰 없음")
    return body["access_token"], rotated


def pack(lines: list[str], header: str) -> list[str]:
    """알림 줄들을 200자 이하 메시지 여러 개로 묶는다(줄은 자르지 않고, 너무 긴 줄만 줄임)."""
    msgs, cur = [], header
    for ln in lines:
        ln = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", ln.replace("**", ""))  # 마크다운 링크 → 글자만
        if len(ln) > TEXT_LIMIT - 10:
            ln = ln[:TEXT_LIMIT - 11] + "…"
        if len(cur) + 1 + len(ln) > TEXT_LIMIT:
            msgs.append(cur)
            cur = ln
        else:
            cur = f"{cur}\n{ln}" if cur else ln
    if cur:
        msgs.append(cur)
    if len(msgs) > MAX_MESSAGES:
        rest = len(msgs) - (MAX_MESSAGES - 1)
        msgs = msgs[:MAX_MESSAGES - 1] + [f"외 {rest}개 묶음 — 저장소 Issues의 알림 이슈에서 전체를 보세요."]
    return msgs


def send(texts: list[str], link: str, state_dir: Path, key: str | None,
         client: httpx.Client | None = None) -> dict:
    token, rotated = access_token(state_dir, key, client)
    sent = 0
    for t in texts:
        obj = {"object_type": "text", "text": t[:TEXT_LIMIT], "link": {"web_url": link, "mobile_web_url": link},
               "button_title": "사이트 열기"}
        _post(SEND_URL, {"template_object": json.dumps(obj, ensure_ascii=False)},
              headers={"Authorization": f"Bearer {token}"}, client=client)
        sent += 1
    return {"sent": sent, "token_rotated": rotated}
