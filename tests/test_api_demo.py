"""Demo API: only server-created controlled Git worktrees may be fixed."""
from fastapi.testclient import TestClient
import pytest

import patch_docket.api as api


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(api, "_demo_root", tmp_path)
    api._demo_sessions.clear()
    return TestClient(api.app)


def test_demo_prepare_creates_real_staged_change_and_api_can_fix(client):
    prepared = client.post("/api/demo/prepare", json={})
    assert prepared.status_code == 200, prepared.text
    body = prepared.json()
    assert body["scenario"] == "intentional_argument_mismatch"
    assert body["report"]["staged_files"] == 1
    assert body["report"]["summary"]["possible_call_mismatches"] == 1
    assert any(
        t["file"] == "tests/test_service.py"
        for t in body["report"]["suggested_tests"]
    )
    repo_path = body["repository_path"]
    path = __import__("pathlib").Path(repo_path)
    assert (path / ".git").exists()

    repaired = client.post(
        "/api/demo/fix", json={"demo_token": body["demo_token"]}
    )
    assert repaired.status_code == 200, repaired.text
    data = repaired.json()
    assert data["repository_path"] == repo_path
    assert data["scenario"] == "repaired_caller"
    assert data["report"]["staged_files"] == 2
    assert data["report"]["possible_call_mismatches"] == []


def test_fix_requires_known_session(client):
    result = client.post("/api/demo/fix", json={"demo_token": "a" * 30})
    assert result.status_code == 404


def test_demo_creation_blocked_from_untrusted_web_origin(client):
    result = client.post(
        "/api/demo/prepare",
        json={},
        headers={"Origin": "https://untrusted.example"},
    )
    assert result.status_code == 403
