import json

from patch_docket.collect_prs import collect_repos


class FakeResponse:
    def __init__(self, value):
        self.value = value
        self.status_code = 200
    def raise_for_status(self):
        pass
    def json(self):
        return self.value


class FakeSession:
    def __init__(self):
        self.headers = {}
    def get(self, url, params, timeout):
        if url.endswith("/pulls"):
            if params["page"] > 1:
                return FakeResponse([])
            return FakeResponse([{
                "number": 1, "html_url": "https://github.com/x/y/pull/1",
                "created_at": "2025-03-01T00:00:00Z",
                "merged_at": "2025-03-02T00:00:00Z",
                "changed_files": 1,
                "base": {"sha": "base"}, "head": {"sha": "head"},
            }, {
                "number": 2, "merged_at": None,
            }])
        if url.endswith("/pulls/1/files"):
            return FakeResponse([{
                "filename": "src/auth.py", "status": "modified",
                "additions": 3, "deletions": 2,
            }])
        raise AssertionError(url)


def test_collect_candidates_are_unlabeled(tmp_path):
    out = tmp_path / "cases.jsonl"
    manifest = collect_repos(out, ["x/y"], per_repo=1, session=FakeSession())
    cases = [json.loads(s) for s in out.read_text().splitlines()]
    assert manifest["cases"] == 1
    assert cases[0]["impact_annotation"] is None
    assert cases[0]["label_status"] == "unlabeled"
    assert cases[0]["file_changes"][0]["path"] == "src/auth.py"


def test_reject_invalid_repo(tmp_path):
    import pytest
    with pytest.raises(ValueError, match="Bad repository"):
        collect_repos(tmp_path / "x.jsonl", ["invalid"], session=FakeSession())
