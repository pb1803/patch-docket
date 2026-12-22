# Patch Docket research model card — v0.1

**Model type:** comparison among logistic regression and histogram gradient boosting on ten tabular features (seven directly from git diff, three deterministic derived ratios). A constant-prior dummy is included as a comparison baseline.

**Intended use:** exploratory *ranking* of staged changes for inspection, across potentially unseen repositories.

**Not intended for:** proving code will fail, asserting a vulnerability, deciding release gates without human review, attributing developer quality, or identifying files that actually break.

**Target:** SZZ-identified bug-inducing commit (`y`); the label is heuristic and incomplete.

**Training data:** CC BY 4.0 *git-jit-defects* (Kus 2026), 360k+ historical commits from 48 repositories. See `docs/DATASET.md`.

**Risk/limitations:**
1. SZZ creates noisy positives and incomplete negatives; the label is about later fixes, not immediate CI outcome.
2. The dataset spans commits; a local `git add` stage can include changes much larger or smaller than training commits.
3. Different languages, project norms, time periods and test-file naming rules cause distribution shifts.
4. A model's 0–1 score is **not a calibrated probability of breakage**.
5. No explanation or structural edge is inferred by the model; that will be a separate deterministic graph engine.
6. This is a research baseline, not a substitute for tests and human code review.

**Splitting:** deterministic repo-disjoint train, validation and test, no repository overlap. Validation chooses model and threshold; held-out test metrics include prevalence, ROC-AUC, average precision, Brier, F1, precision/recall and confusion matrix.

**Version, training source hash, selected model and measured test metrics:** published *by the execution* in GitHub Actions training artifact as `metrics.json`. This document does not invent evaluation numbers.

**Security:** never deserialize a joblib model from untrusted sources. Training artifacts come from this repository's workflow.

## First measured run (2026-12-17)

See [RESULTS.md](RESULTS.md) and the [completed GitHub training run](https://github.com/pb1803/patch-docket/actions/runs/50027655594). Its held-out repo-disjoint evaluation produced ROC-AUC 0.8069, AP 0.4071 (test positive rate 0.1304), and F1 0.4359 using a validation-selected threshold. These are SZZ-label benchmark scores, **not** probabilities that a developer's staged change will break.

## Deployed serving and independent external outcome check (2026-12-22)

The original trusted trained model was exported into `web/model/risk_v1.json` with **256-case exact parity** against scikit-learn and is hosted at [the Vercel model endpoint](https://patch-docket.vercel.app/api/model/score). This avoids loading an untrusted pickle in the serverless service. GET returns model status, source training run, and parity data. POST accepts the seven training-derived Git diff features.

A separate [external observed-CI evaluation](EXTERNAL_CI_EVAL.md) measured **ROC-AUC 0.4596 / F1 0.0** on 33 recent independently scored commits when using *observed GitHub check outcomes* as the target. **This does not validate SZZ risk ranking as a predictor of CI failure or real defects.** The model remains deployed as an explicitly experimental research tool only.
