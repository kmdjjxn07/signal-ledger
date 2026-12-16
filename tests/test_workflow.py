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
