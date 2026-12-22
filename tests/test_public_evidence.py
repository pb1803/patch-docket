"""Public source architecture and real GitHub checks, without code execution."""
import base64
from unittest.mock import Mock
from patch_docket.public_explorer import source_relationships, github_checks


def test_source_graph_links_real_local_imports():
    session = Mock()
    response = Mock(status_code=200)
    response.json.return_value = {
        "encoding": "base64",
        "content": base64.b64encode(
            b"from core import verify\n\ndef process():\n    return verify('x')\n"
        ).decode(),
    }
    session.get.return_value = response
    graph = source_relationships(["service.py", "core.py"], "https://api.github.com/repos/o/r", session)
    assert graph["sources_inspected"] == 1 or graph["sources_inspected"] == 2
    assert {"from": "service.py", "to": "core.py", "kind": "static_import",
            "evidence_line": 1} in graph["edges"]


def test_failing_check_run_does_not_implicitly_claim_project_broken():
    session = Mock()
    response = Mock(status_code=200)
    response.json.return_value = {"check_runs": [
        {"name": "Build", "status": "completed", "conclusion": "failure",
         "html_url": "https://github.com/example/example/actions/runs/1"}
    ]}
    session.get.return_value = response
    status = github_checks("https://api.github.com/repos/example/example", "a"*40, session)
    assert status["state"] == "failing_checks_observed"
    assert status["checks"][0]["conclusion"] == "failure"


def test_no_checks_is_not_success():
    session = Mock()
    response = Mock(status_code=200)
    response.json.return_value = {"check_runs": []}
    session.get.return_value = response
    assert github_checks("https://api.github.com/repos/o/r", "a"*40, session)["state"] == "no_checks_reported"
