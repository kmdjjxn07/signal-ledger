"""카카오톡 나에게 보내기: 묶기, 토큰 갱신·암호화 저장, 허용 주소만 호출(가짜 서버)."""
import json
from urllib.parse import parse_qs

import httpx
import pytest

from app.config import get_settings
from app.providers import kakao
from app.state import generate_key


@pytest.fixture()
def kakao_env(monkeypatch):
    monkeypatch.setenv("KAKAO_REST_API_KEY", "rest-key")
    monkeypatch.setenv("KAKAO_REFRESH_TOKEN", "seed-refresh")
    get_settings.cache_clear() if hasattr(get_settings, "cache_clear") else None
    yield
    get_settings.cache_clear() if hasattr(get_settings, "cache_clear") else None


def fake_client(calls, rotate=False):
    def handler(request: httpx.Request):
        body = parse_qs(request.content.decode())
        calls.append((str(request.url), body, request.headers.get("Authorization")))
        if str(request.url) == kakao.TOKEN_URL:
            out = {"access_token": "acc-1", "expires_in": 21599}
            if rotate:
                out["refresh_token"] = "new-refresh"
            return httpx.Response(200, json=out)
        if str(request.url) == kakao.SEND_URL:
            return httpx.Response(200, json={"result_code": 0})
        return httpx.Response(404)
    return httpx.Client(transport=httpx.MockTransport(handler))


def test_pack_respects_200_chars_and_strips_markdown():
    lines = [f"- 🚨 위험 경고 — 종목{i}(00000{i}): [주요사항보고서(유상증자결정)](https://dart.test/{i}) (DART 공시)"
             for i in range(30)]
    msgs = kakao.pack(lines, "[시그널 원장] 12/14 16:30")
    assert all(len(m) <= kakao.TEXT_LIMIT for m in msgs)
    assert len(msgs) <= kakao.MAX_MESSAGES and "외" in msgs[-1]
    assert "https://dart.test" not in msgs[0] and "주요사항보고서(유상증자결정)" in msgs[0]


def test_send_refreshes_and_stores_rotated_token_encrypted(kakao_env, tmp_path):
    key = generate_key()
    calls = []
    out = kakao.send(["안녕"], "https://example.test/", tmp_path, key, client=fake_client(calls, rotate=True))
    assert out == {"sent": 1, "token_rotated": True}
    assert calls[0][1]["refresh_token"] == ["seed-refresh"] and calls[1][2] == "Bearer acc-1"
    tmpl = json.loads(calls[1][1]["template_object"][0])
    assert tmpl["object_type"] == "text" and tmpl["link"]["web_url"] == "https://example.test/"
    stored = (tmp_path / kakao.TOKEN_FILE).read_text()
    assert "new-refresh" not in stored  # 암호문만
    calls.clear()
    kakao.send(["다음"], "https://example.test/", tmp_path, key, client=fake_client(calls))
    assert calls[0][1]["refresh_token"] == ["new-refresh"]  # 다음 실행은 갱신된 토큰 사용
    assert {c[0] for c in calls} <= {kakao.TOKEN_URL, kakao.SEND_URL}


def test_new_secret_overrides_stored_token(kakao_env, tmp_path, monkeypatch):
    key = generate_key()
    kakao.send(["a"], "https://e.test/", tmp_path, key, client=fake_client([], rotate=True))
    monkeypatch.setenv("KAKAO_REFRESH_TOKEN", "reconnected-refresh")  # 다시 연결해서 Secret을 바꿈
    get_settings.cache_clear() if hasattr(get_settings, "cache_clear") else None
    calls = []
    kakao.send(["b"], "https://e.test/", tmp_path, key, client=fake_client(calls))
    assert calls[0][1]["refresh_token"] == ["reconnected-refresh"]


def test_failure_raises_kakao_error(kakao_env, tmp_path):
    client = httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(401, json={"error_code": "KOE322"})))
    with pytest.raises(kakao.KakaoError) as e:
        kakao.send(["x"], "https://e.test/", tmp_path, generate_key(), client=client)
    assert "rest-key" not in str(e.value) and "seed-refresh" not in str(e.value)


def test_ci_sends_connection_check_once(kakao_env, tmp_path, monkeypatch, calendar_2026):
    from app import ci
    sent = []
    monkeypatch.setattr(kakao, "send", lambda texts, link, sd, key, client=None: sent.append(texts) or
                        {"sent": 1, "token_rotated": False})
    monkeypatch.setattr(ci, "NOTIFY_FILE", tmp_path / "_notify.md")
    from datetime import datetime, timezone
    now = datetime(2026, 12, 14, 8, 0, tzinfo=timezone.utc)
    ci.write_notification([], now)
    ci.write_notification([], now)
    assert len(sent) == 1 and "연결" in sent[0][0]
