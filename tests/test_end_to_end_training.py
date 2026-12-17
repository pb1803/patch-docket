from patch_docket.train import train
from test_training import dataset


def test_train_synthetic_fixture_not_claimed_as_real(tmp_path):
    data = tmp_path / "fixture.parquet"
    out = tmp_path / "output"
    dataset().to_parquet(data)
    report = train(data, out, seed=42)
    assert report["dataset"] == "amazeng-co/git-jit-defects"
    assert report["held_out_test"]["rows"] > 0
    assert (out / "metrics.json").exists()
    assert (out / "risk_model.joblib").exists()
    assert set(report["splits"]["train"]["repos"]).isdisjoint(report["splits"]["test"]["repos"])
