"""Phase 4 API contract, local origin restrictions and non-mutating scans."""
import subprocess

import pytest
from fastapi.testclient import TestClient

from patch_docket.api import app


@pytest.fixture()
def client():
    return TestClient(app)


@pytest.fixture()
def project(tmp_path):
    def git(*args):
        subprocess.run(["git", *args], cwd=tmp_path, check=True,
                       capture_output=True)
    git("init")
    git("config", "user.email", "api@example.invalid")
    git("config", "user.name", "API")
    (tmp_path / "core.py").write_text("def helper(token):\n    return bool(token)\n")
    (tmp_path / "client.py").write_text(
        "from core import helper\n\ndef consumer():\n    return helper('ok')\n")
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests/test_consumer.py").write_text(
        "from client import consumer\n\ndef test_consumer():\n    assert consumer()\n")
    git("add", ".")
    git("commit", "-m", "baseline")
    (tmp_path / "core.py").write_text(
        "def helper(token, strict):\n    return bool(token)\n")
    git("add", "core.py")
    return tmp_path


def test_health_reports_scope(client):
    result = client.get("/api/health")
    assert result.status_code == 200
    assert result.json()["other_languages"] == "js_ts_ast_and_git_diff"


def test_scan_returns_real_graph_without_modifying_index(client, project):
    before = subprocess.run(["git", "diff", "--cached", "--binary"],
                            cwd=project, capture_output=True, check=True).stdout
    result = client.post("/api/scan", json={
        "repository_path": str(project), "max_hops": 4,
        "include_graph": True,
    })
    assert result.status_code == 200, result.text
    data = result.json()
    assert data["staged_files"] == 1
    assert data["graph"]["nodes"]
    assert data["graph"]["edges"]
    assert data["summary"]["possible_call_mismatches"] == 1
    assert data["suggested_tests"]
    after = subprocess.run(["git", "diff", "--cached", "--binary"],
                           cwd=project, capture_output=True, check=True).stdout
    assert before == after


def test_scan_without_graph(client, project):
    result = client.post("/api/scan", json={
        "repository_path": str(project), "include_graph": False,
    })
    assert result.status_code == 200
    assert result.json()["graph"] is None


def test_disallow_unknown_browser_origin(client, project):
    result = client.post("/api/scan", json={"repository_path": str(project)},
                         headers={"Origin": "https://evil.example"})
    assert result.status_code == 403


def test_allow_vite_browser_origin(client, project):
    result = client.post("/api/scan", json={"repository_path": str(project)},
                         headers={"Origin": "http://localhost:5173"})
    assert result.status_code == 200
    assert result.headers["access-control-allow-origin"] == "http://localhost:5173"


def test_reject_invalid_repo(client, tmp_path):
    result = client.post("/api/scan", json={"repository_path": str(tmp_path)})
    assert result.status_code == 404


def test_reject_nested_folder_inside_valid_repo(client, project):
    nested = project / "tests"
    response = client.post("/api/scan", json={"repository_path": str(nested)})
    assert response.status_code == 404
    assert "repository root" in response.json()["detail"]


def test_reject_invalid_hops(client, project):
    result = client.post("/api/scan", json={
        "repository_path": str(project), "max_hops": 0,
    })
    assert result.status_code == 422


def test_model_requires_explicit_user_trust(client, project):
    result = client.post("/api/scan", json={
        "repository_path": str(project), "model_path": "model.joblib",
    })
    assert result.status_code == 400
    assert "explicitly trust" in result.json()["detail"]



def test_reject_dns_rebinding_host_for_local_json_api(client):
    response = client.get("/api/health", headers={"Host": "external.example"})
    assert response.status_code == 403


def test_normal_testclient_host_still_allowed(client):
    assert client.get("/api/health").status_code == 200
