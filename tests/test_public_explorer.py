"""Public GitHub URL triage: bounded requests and explicit uncertainty."""
from unittest.mock import Mock
import pytest
from fastapi.testclient import TestClient

from patch_docket.api import app
from patch_docket.public_explorer import (
    PublicRepositoryError, analyze_public, parse_repository, architecture,
    classify_commit,
)


@pytest.mark.parametrize("value,expected", [
    ("https://github.com/psf/requests", ("psf", "requests")),
    ("https://www.github.com/pallets/flask.git", ("pallets", "flask")),
    ("psf/requests", ("psf", "requests")),
])
def test_valid_public_repository_input(value, expected):
    assert parse_repository(value) == expected


@pytest.mark.parametrize("value", [
    "http://github.com/owner/repo",
    "https://evil.example/owner/repo",
    "https://github.com/owner/repo?evil=1",
    "https://github.com/owner/repo/tree/main",
    "https://github.com@evil.example/owner/repo",
    "file:///etc/passwd",
    "../repo",
])
def test_invalid_or_unsafe_url(value):
    with pytest.raises(PublicRepositoryError):
        parse_repository(value)


def sample_session():
    sha = "a" * 40
    mocks = [
        {"default_branch": "main", "private": False, "stargazers_count": 42,
         "description": "Demo", "pushed_at": "2026-12-01T00:00:00Z"},
        [{"sha": sha, "commit": {"message": "Update public handler",
                                "author": {"date": "2026-12-02T00:00:00Z"}}}],
        {"tree": [{"type": "blob", "path": "package.json"},
                  {"type": "blob", "path": "src/index.ts"},
                  {"type": "blob", "path": "tests/index.test.ts"}],
         "truncated": False},
        {"files": [{"filename": "src/index.ts", "status": "modified"}],
         "stats": {"additions": 7, "deletions": 2},
         "commit": {"verification": {"verified": True}}},
    ]
    result = Mock()
    response = []
    for data in mocks:
        obj = Mock()
        obj.status_code = 200
        obj.json.return_value = data
        response.append(obj)
    result.get.side_effect = response
    return result


def test_public_explorer_bounded_public_metadata_not_bug_proof():
    session = sample_session()
    result = analyze_public("https://github.com/owner/repo", session=session)
    assert session.get.call_count == 4
    assert all(c.args[0].startswith("https://api.github.com/repos/owner/repo")
               for c in session.get.call_args_list)
    assert all(c.kwargs["allow_redirects"] is False
               for c in session.get.call_args_list)
    assert result["architecture"]["technologies"] == ["Node.js packages"]
    assert result["architecture"]["tracked_file_count"] == 3
    assert result["commits"][0]["review"]["level"] == "lower"
    assert result["commits"][0]["ci_status"] == "not_checked"
    assert result["assessment"]["result"] == "not_verified"


def test_architecture_is_filename_inference_not_runtime_graph():
    result = architecture(["src/main.py", "src/models/user.py", "tests/test_main.py"])
    assert result["tracked_file_count"] == 3
    assert "not verified" in result["interpretation"]


def test_priority_does_not_claim_failure_probability():
    result = classify_commit(
        [{"filename": f"src/f{i}.ts"} for i in range(15)],
        {"additions": 1100, "deletions": 50},
    )
    assert result["level"] == "higher"
    assert "not a defect prediction" in result["basis"]


def test_public_endpoint_rejects_private_remote_and_bad_url(monkeypatch):
    client = TestClient(app)
    response = client.post("/api/public/analyze",
                           json={"repository_url": "https://evil.example/a/b"})
    assert response.status_code == 400
    assert "Only HTTPS" in response.json()["detail"]

    def deny(*args, **kwargs):
        raise PublicRepositoryError("Repository not found", 404)

    monkeypatch.setattr("patch_docket.api.analyze_public", deny)
    response = client.post("/api/public/analyze",
                           json={"repository_url": "https://github.com/foo/bar"})
    assert response.status_code == 404


def test_public_endpoint_success_with_mocked_network(monkeypatch):
    monkeypatch.setattr("patch_docket.api.analyze_public",
                        lambda *args, **kwargs: {"repository": {"full_name": "foo/bar"},
                                                 "assessment": {"result": "not_verified"}})
    response = TestClient(app).post("/api/public/analyze",
                                   json={"repository_url": "foo/bar", "recent_commits": 4})
    assert response.status_code == 200
    assert response.json()["assessment"]["result"] == "not_verified"
