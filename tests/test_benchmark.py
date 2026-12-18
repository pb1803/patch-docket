"""Read-only benchmark schema and actual Git snapshot integration."""
import subprocess

from patch_docket.benchmark import benchmark_one, run


def test_benchmark_on_actual_git_repository(tmp_path):
    def git(*args):
        return subprocess.run(["git", *args], cwd=tmp_path,
                              check=True, capture_output=True).stdout
    git("init")
    git("config", "user.email", "benchmark@example.invalid")
    git("config", "user.name", "Benchmark Test")
    (tmp_path / "core.py").write_text("def work():\n return True\n")
    (tmp_path / "client.py").write_text(
        "from core import work\n\ndef main():\n return work()\n")
    git("add", ".")
    git("commit", "-m", "baseline")
    result = benchmark_one(tmp_path)
    assert result["parsed_files"] == 2
    assert result["parse_errors"] == 0
    assert result["detected_symbols"] == 2
    assert result["resolved_call_edges"] == 1
    assert result["static_call_expressions"] == 1
    assert result["revision_sha"]
    assert result["seconds"]["total"] >= 0
    wrapper = run([tmp_path])
    assert wrapper["benchmark_type"] == "unlabeled_read_only_real_repository"
    assert len(wrapper["repositories"]) == 1


def test_coverage_is_not_claimed_as_accuracy(tmp_path):
    # The library declares a semantic boundary: even perfect AST-call
    # resolution must not be presented as empirical impact accuracy.
    from patch_docket.benchmark import run
    assert "not real-world accuracy" in " ".join(run([])["limitations"])



def test_optional_memory_profile_uses_separate_pass(tmp_path):
    import subprocess
    from patch_docket.benchmark import run
    subprocess.run(["git", "init"], cwd=tmp_path, check=True, capture_output=True)
    subprocess.run(["git", "config", "user.email", "sample@example.invalid"],
                   cwd=tmp_path, check=True, capture_output=True)
    subprocess.run(["git", "config", "user.name", "Sample"],
                   cwd=tmp_path, check=True, capture_output=True)
    (tmp_path / "sample.py").write_text("def f():\n return 1\n")
    subprocess.run(["git", "add", "sample.py"], cwd=tmp_path, check=True, capture_output=True)
    subprocess.run(["git", "commit", "-m", "sample"], cwd=tmp_path,
                   check=True, capture_output=True)
    report = run([tmp_path], profile_memory=True)
    assert report["repositories"][0]["peak_traced_python_allocations_mib"] >= 0
    assert "unmanaged native RSS" in report["repositories"][0]["memory_metric"]
    assert report["schema_version"] == "0.2"
