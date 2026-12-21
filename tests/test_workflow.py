"""GitHub Actions 워크플로 설정 점검."""
from pathlib import Path

import pytest

WF = Path(__file__).resolve().parent.parent / ".github" / "workflows" / "ledger.yml"


def test_pages_deploy_retries_once_on_failure():
    yaml = pytest.importorskip("yaml")
    data = yaml.safe_load(WF.read_text(encoding="utf-8"))
    job = data["jobs"]["run"]
    steps = {s.get("id"): s for s in job["steps"] if s.get("id")}

    first = steps["deploy"]
    assert first["uses"].startswith("actions/deploy-pages@")
    assert first.get("continue-on-error") is True

    retry = steps["deploy_retry"]
    assert retry["uses"].startswith("actions/deploy-pages@")
    assert retry["if"] == "steps.deploy.outcome == 'failure'"
    # 재시도는 실패 시 실행이 실패로 보이도록 continue-on-error 없이 둔다.
    assert not retry.get("continue-on-error")

    assert "deploy_retry" in job["environment"]["url"]


def test_workflow_never_has_order_paths():
    text = WF.read_text(encoding="utf-8").lower()
    for bad in ("order-cash", "order-credit", "/trading/order"):
        assert bad not in text


def test_checkout_uses_latest_main_not_trigger_sha():
    """대기열에서 늦게 시작한 실행도 최신 main(state/)에서 시작해야 저장 충돌이 안 난다."""
    yaml = pytest.importorskip("yaml")
    data = yaml.safe_load(WF.read_text(encoding="utf-8"))
    steps = data["jobs"]["run"]["steps"]
    co = next(s for s in steps if str(s.get("uses", "")).startswith("actions/checkout@"))
    assert co.get("with", {}).get("ref") == "main"
    save = next(s for s in steps if s.get("name") == "상태 저장(커밋)")
    assert "git rebase --abort" in save["run"]
