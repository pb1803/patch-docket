# Patch Docket

**Evidence-driven code-change impact analysis.** This repository is Project 2 of the resume portfolio: a developer tool that will combine deterministic dependency graphs with an *experimental* machine-learned defect-risk ranking.

> **Current scope:** The data pipeline, training/evaluation code, staged-diff feature extraction, and an opt-in local scoring CLI are implemented. Graph-based impact explanation and a dashboard are future milestones. The ML score is **not** a proven prediction of failures in an individual project.

## What is different from Preflight?

- **UnifyCI / Preflight** researches **CI failure** prediction from PR diffs.
- **Patch Docket** will detect potentially impacted symbols/modules and rank **defect-inducing change** risk.
- A failed CI run, a bug-inducing commit, and a dependent file are *three different targets*. We do not mix their ground-truth labels.
- We studied the pipeline in [pb1803/preflight](https://github.com/pb1803/preflight), but Patch Docket's code and labels are separate.

## Build and use

Python 3.10+ and Git are required. CPU-only training is supported.

```bash
git clone https://github.com/pb1803/patch-docket.git
cd patch-docket
python -m venv .venv
# Windows PowerShell: .venv\Scripts\Activate.ps1
# macOS/Linux: source .venv/bin/activate
python -m pip install -e ".[dev]"
pytest -q
```

### Download the labeled dataset (not committed to Git)

```bash
python -m patch_docket.data --output data/raw/commits.parquet
python -m patch_docket.audit --data data/raw/commits.parquet --output artifacts/dataset_audit.json
```

### Train and evaluate

```bash
python -m patch_docket.train --data data/raw/commits.parquet --output artifacts
```

Outputs: `artifacts/risk_model.joblib` and `artifacts/metrics.json`. The report records source-data SHA256, the repository-disjoint train/validation/test membership, class balance, validation candidates and held-out test metrics.

**Automated training:** See GitHub **Actions → Train risk baseline**. A successful run uploads model, provenance, audit and metrics as an Actions artifact. A model binary is intentionally not committed: GitHub source control remains small, and artifacts are tied to a particular training run. If Actions are disabled, the commands above work locally.

### Scan staged changes

From any Git repository:

```bash
git add .
patch-docket scan --repo .
patch-docket scan --repo . --model /path/to/artifacts/risk_model.joblib
```

Only run models created/trusted by you: joblib uses pickle deserialization. If no trained model is available, the CLI still shows its deterministic feature report.

## Architecture

```text
Source dataset (SZZ-labeled commits)
  -> explicit download + SHA256 manifest
  -> schema and duplication checks
  -> repo-disjoint train/val/test
  -> dummy / logistic / histogram-GB validation comparison
  -> threshold tuned on validation ONLY
  -> held-out repo evaluation
  -> risk_model.joblib + metrics.json

Developer's local Git index (staged diff)
  -> safe git diff parser
  -> exact inference feature vector
  -> optional model ranking + uncertainty warning

Next milestones:
  AST import/call graph -> reverse-impact traversal -> explainable evidence
  test recommendations -> UI visualization -> package/publish
```

## Data licensing & scientific caveats

- Primary dataset: [amazeng-co/git-jit-defects](https://huggingface.co/datasets/amazeng-co/git-jit-defects) (Mustafa Abdullah Kus, 2026), **CC BY 4.0**; credit in [DATASET.md](docs/DATASET.md).
- Approximately 360k commits / 48 public repositories; labels are inferred using **SZZ**, not manually confirmed defects.
- Only **seven features** that can be derived from a Git diff at scan time are used: `nfiles, la, ld, hunks, ndirs, nexts, test_ratio`. We exclude author/commit history label-derived features that would not be available at inference.
- Repo-disjoint splits hold back *unseen projects* rather than letting one project's commits appear in training and test. Validation metrics determine model selection; only then is the held-out test measured.
- Feature extraction semantics between this dataset and our CLI must be audited using fresh source repositories before production. Report scores should not be presented as calibrated probabilities of an actual breakage.
- No private code leaves the machine during a local staged scan. Downloading public training data requires internet access.

Read [plan.md](plan.md), [progress.md](progress.md), [docs/DATASET.md](docs/DATASET.md), and [docs/MODEL_CARD.md](docs/MODEL_CARD.md).

## Separate future impact-training collection

Merged PR metadata is gathered as *unlabeled* review candidates, with no false ground-truth labels:

```bash
python -m patch_docket.collect_prs --per-repo 15
```

GitHub Actions → **Collect impact candidates** automatically collects a small sample of merged PR links and changed-path metadata from Flask, pytest and FastAPI and stores the sample as an Actions artifact. See [docs/IMPACT_ANNOTATION.md](docs/IMPACT_ANNOTATION.md). This dataset does **not** participate in risk-model training.
