"""Convert a trusted sklearn HistGradientBoosting model into portable JSON."""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path
import joblib
import numpy as np


def portable_predict(data: dict, values: list[float]) -> float:
    from math import exp
    row = [float(data["impute_medians"][i]) if not np.isfinite(v) else float(v)
           for i, v in enumerate(values)]
    raw = float(data["baseline"])
    for tree in data["trees"]:
        index = 0
        for _ in range(100):
            feature, threshold, left, right, missing_left, score, leaf = tree[index]
            if leaf:
                raw += score
                break
            value = row[feature]
            index = left if (not np.isfinite(value) and missing_left) or value <= threshold else right
        else:
            raise ValueError("Invalid model tree cycle")
    return float(1 / (1 + exp(-raw)))


def export(model_path: Path, metrics_path: Path) -> dict:
    # SECURITY: joblib is pickle. Only use the trusted pinned training artifact.
    payload = joblib.load(model_path)
    pipeline = payload["model"]
    if tuple(pipeline.named_steps) != ("simpleimputer", "histgradientboostingclassifier"):
        raise ValueError("Unexpected model architecture")
    classifier = pipeline.named_steps["histgradientboostingclassifier"]
    if list(classifier.classes_) != [0, 1]:
        raise ValueError("Expected binary risk classifier")
    trees = []
    for stage in classifier._predictors:
        if len(stage) != 1 or any(node["is_categorical"] for node in stage[0].nodes):
            raise ValueError("Unsupported model tree")
        trees.append([
            [int(node["feature_idx"]), float(node["num_threshold"]),
             int(node["left"]), int(node["right"]), bool(node["missing_go_to_left"]),
             float(node["value"]), bool(node["is_leaf"])]
            for node in stage[0].nodes
        ])
    metrics = json.loads(metrics_path.read_text())
    data = {
        "schema_version": "1.0",
        "model_kind": "histogram_gradient_boosting_binary",
        "target": "SZZ-labeled historical bug-inducing commit (weak labels)",
        "warning": "NOT a probability of runtime failure or an automated release gate.",
        "features": list(payload["features"]),
        "threshold_from_validation": float(payload["threshold"]),
        "baseline": float(classifier._baseline_prediction.flat[0]),
        "impute_medians": pipeline.named_steps["simpleimputer"].statistics_.tolist(),
        "trees": trees,
        "provenance": {
            "training_run": "https://github.com/pb1803/patch-docket/actions/runs/50027655594",
            "model_sha256": hashlib.sha256(model_path.read_bytes()).hexdigest(),
            "dataset_sha256": metrics.get("dataset_sha256"),
            "held_out_test": metrics.get("held_out_test"),
        },
    }
    rng = np.random.default_rng(42)
    lo = np.array([1, 0, 0, 0, 1, 0, 0, 0, 0, 0], dtype=float)
    hi = np.array([80, 2000, 2000, 100, 20, 12, 1, 4000, 1, 100], dtype=float)
    cases = rng.uniform(lo, hi, size=(256, 10))
    for i in range(10):
        cases[i, i] = np.nan
    reference = pipeline.predict_proba(cases)[:, 1]
    observed = np.array([portable_predict(data, row.tolist()) for row in cases])
    maximum = float(np.max(np.abs(reference - observed)))
    if maximum > 1e-12:
        raise AssertionError(f"Portable inference differs from sklearn: {maximum}")
    data["numerical_parity"] = {"cases": 256, "max_abs_error": maximum,
                                 "tolerance": 1e-12}
    return data


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument("--model", required=True, type=Path)
    p.add_argument("--metrics", required=True, type=Path)
    p.add_argument("--output", type=Path, default=Path("web/model/risk_v1.json"))
    args = p.parse_args(argv)
    artifact = export(args.model, args.metrics)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(artifact, separators=(",", ":")) + "\n")
    print(json.dumps({"output": str(args.output),
                      "numerical_parity": artifact["numerical_parity"]}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
