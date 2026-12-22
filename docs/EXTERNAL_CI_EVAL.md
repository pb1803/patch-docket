# External observed-CI evaluation — December 22, 2026

**Run:** https://github.com/pb1803/patch-docket/actions/runs/51115207200

**Downloadable raw JSON:** https://github.com/pb1803/patch-docket/actions/runs/51115207200/artifacts/17570756905

## Research question

Does a model originally trained on SZZ-labeled historical bug-inducing commits generalize to predicting a *different outcome*: observed failing GitHub check-runs on recent commits from independent public repositories?

The answer for this **small sampled external CI-outcome proxy cohort is no**. The model did not distinguish failed checks from successful checks in this cohort and should **not** be positioned as a reliable CI/release-failure prediction model.

## Method

The evaluation recorded up to ten recent commits from each of four independent repositories. For each commit, it queried actual GitHub check-run conclusions, derived the seven original model features from the commit's published diff and queried the live deployed portable model. It **did not retrain or adjust the threshold** based on these external observations.

| Repository | Commits seen | Check-labeled | Fully scored |
|---|---:|---:|---:|
| psf/requests | 10 | 10 | 10 |
| pallets/flask | 10 | 10 | 8 |
| encode/httpx | 10 | 6 | 6 |
| pydantic/pydantic | 10 | 9 | 9 |
| **Total** | **40** | **35** | **33** |

Five commits lacked a usable completed check outcome; two others had incomplete patch features. No model score was fabricated for the latter.

## Observations

| Proxy metric | Measured |
|---|---:|
| Fully scored commits | 33 |
| Observed failing-check outcomes | 17 |
| Observed non-failing-check outcomes | 16 |
| ROC-AUC (CI proxy) | **0.4596** |
| Average precision (CI proxy) | **0.4889** |
| F1 at original SZZ validation threshold | **0.0000** |
| Precision / recall at that threshold | **0.0000 / 0.0000** |
| Brier score against CI proxy (not a calibration claim) | 0.4632 |

The original SZZ research test had ROC-AUC 0.8069 and average precision 0.4071, but these numbers have *different targets and different prevalence* and must **not** be conflated or compared as if they measure the same task.

## Interpretation & release consequence

**Deployment engineering is complete; predictive external validity for CI breakage is not.** A live endpoint returns the original research SZZ rank with numerical parity. The endpoint is suitable to demonstrate model serving and to support research, but *not* as the authoritative "is this commit safe to ship?" answer.

The product exposes observed check-run failures as direct evidence and uses a clear **NOT VERIFIED** status for overall release readiness. It never silently upgrades the experimental model's weak-label score to a confirmed defect finding.

This sample is small and recent commits may include workflow changes, flaky tests, unrelated infrastructure failures, incomplete public checks, and selection bias. Success does not prove absence of bugs; failure does not prove a code regression.

## Next research track — outside the current shipped contract

A true model targeting CI failure requires a larger, time-aware, independently labeled dataset with reproducible check-run outcomes, class-balanced validation at repository level, robust abstention and calibration. Separate human-adjudicated impact labels would additionally be needed to validate dependency/call mismatch accuracy in production.

**Do not deploy an untested retrained classifier in place of the parity-verified SZZ baseline.**
