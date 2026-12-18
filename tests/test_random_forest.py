"""Optional Random Forest as a same-feature, same-split model family comparison."""
from patch_docket.train import candidate_models, train
from test_training import dataset


def test_random_forest_is_opt_in():
    assert "random_forest" not in candidate_models()
    models = candidate_models(include_random_forest=True)
    assert "random_forest" in models
    assert "hist_gradient_boosting" in models
    assert "logistic" in models


def test_held_out_model_selection_with_random_forest(tmp_path):
    parquet = tmp_path / "small.parquet"
    dataset().to_parquet(parquet)
    report = train(parquet, tmp_path / "output", include_random_forest=True)
    assert report["candidate_comparison"]["random_forest_included"]
    assert "random_forest" in report["validation_candidates"]
    assert report["model"] in ("random_forest", "logistic", "hist_gradient_boosting")
