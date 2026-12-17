from patch_docket.audit import audit
from test_training import dataset


def test_audit_has_real_counts(tmp_path):
    path = tmp_path / "input.parquet"
    output = tmp_path / "result.json"
    dataset().to_parquet(path)
    report = audit(path, output)
    assert report["validated_rows"] == 144
    assert report["repositories"] == 12
    assert report["positive_count"] == 36
    assert output.is_file()
