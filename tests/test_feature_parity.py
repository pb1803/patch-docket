"""Cross-language Git feature parity check is deliberately parser-independent."""
import subprocess

from patch_docket.feature_parity import _entries, validate


def git(path, *args):
    return subprocess.run(
        ["git", *args], cwd=path, check=True, capture_output=True
    ).stdout


def init(tmp_path):
    git(tmp_path, "init")
    git(tmp_path, "config", "user.email", "sample@example.invalid")
    git(tmp_path, "config", "user.name", "sample")


def test_binary_numstat_and_rename_protocol():
    normal = b"2\t4\tapp.tsx\x00-\t-\tasset.png\x000\t0\t\x00old.go\x00new.go\x00"
    result = _entries(normal)
    assert result == [
        ("app.tsx", 2, 4),
        ("asset.png", 0, 0),
        ("new.go", 0, 0),
    ]


def test_language_agnostic_actual_staged_git_features(tmp_path):
    init(tmp_path)
    files = {
        "py/main.py": "print(1)\n",
        "js/ui.tsx": "export const a = 1;\n",
        "cpp/main.cpp": "int main(){ return 0; }\n",
        "go/main.go": "package main\nfunc main() {}\n",
        "java/App.java": "class App {}\n",
        "rust/main.rs": "fn main() {}\n",
        "tests/test_main.py": "def test_demo():\n assert True\n",
    }
    for name, value in files.items():
        path = tmp_path / name
        path.parent.mkdir(exist_ok=True)
        path.write_text(value)
    git(tmp_path, "add", ".")
    git(tmp_path, "commit", "-m", "before")
    for name, value in files.items():
        (tmp_path / name).write_text(value + "\n")
    git(tmp_path, "add", ".")
    result = validate(tmp_path)
    assert result["passed"], result["mismatches"]
    assert result["git_reference"]["nfiles"] == len(files)
    assert result["git_reference"]["test_ratio"] == 1 / len(files)
    assert len(result["verified_feature_fields"]) == 7


def test_rename_only_in_actual_git_index(tmp_path):
    init(tmp_path)
    (tmp_path / "start.js").write_text("export const a=1;\n")
    git(tmp_path, "add", ".")
    git(tmp_path, "commit", "-m", "start")
    git(tmp_path, "mv", "start.js", "finish.js")
    result = validate(tmp_path)
    assert result["passed"], result["mismatches"]
    assert result["git_reference"]["nfiles"] == 1
    assert result["git_reference"]["la"] == 0
    assert result["git_reference"]["ld"] == 0
