# Dataset register and provenance

## Primary: git-jit-defects (selected)

- Creator: **Mustafa Abdullah Kus**, 2026.
- Home: https://huggingface.co/datasets/amazeng-co/git-jit-defects
- Raw file: `commits.parquet` from the dataset repository.
- License: **Creative Commons Attribution 4.0 International (CC BY 4.0)**, with attribution required.
- Published contents: approximately **360,463 commits, 48 repositories**, several implementation languages, SZZ-based defect-inducing label `y`.
- Snapshot in source card: April 2026.
- Citation: Kus, Mustafa Abdullah (2026), *git-jit-defects: SZZ-labelled commits with git-only features from 48 repositories*.
- Source documentation: https://huggingface.co/datasets/amazeng-co/git-jit-defects

**The data is not bundled.** Downloading creates an ignored Parquet and a JSON manifest containing its SHA256, exact URL, date and size. The Actions run uploads the manifest and metrics with its model artifact. A changing `main` revision should be made immutable by recording/pinning the upstream revision for future publication.

### Inputs allowed at prediction time
`nfiles`, `la`, `ld`, `hunks`, `ndirs`, `nexts`, `test_ratio`. Derived churn/ratios are computed consistently from these inputs.

### Prohibited from the initial ML experiment
- `a_prior_rate`: historical *SZZ bug-inducing* rate is not observable at the developer's current scan time without hindsight labeling.
- PR checks, merge success and future bug fixes: not interchangeable with SZZ label.
- Author identity, messages and timestamps not present in staged changes.
- Impact graph depth: there is no labeled graph-impact benchmark in this dataset.

### Label quality
SZZ uses blame from later fixes to identify candidate introducing commits. It is noisy, depends on fix-identification heuristics, and excludes defects never fixed during observation. A negative label does not prove no defect. Underlying project source licenses still apply if pulling original patches; this tabular dataset excludes raw diffs.

### Evaluation
- Complete **repository-disjoint** train/validation/test split (fixed seed) to estimate generalization to unseen repositories.
- Validation selects estimator and classification threshold.
- Test is opened only once after validation selection.
- Include dataset prevalence and baseline AP (positive class frequency) alongside score.
- Never compare this task's metrics directly against Preflight's CI-failure AUC.

## Secondary / later sources (not ingested)
- [ApacheJIT](https://github.com/hosseinkshvrz/apachejit) offers commit-level bug-introduction labels and features, primarily Apache/Java ecosystems. Check its specific data-reuse terms before any import.
- [CodeXGLUE defect-detection](https://github.com/microsoft/CodeXGLUE/tree/main/Code-Code/Defect-detection) is a different task (function vulnerability classification), so **not** used as a substitute.
- [Preflight](https://github.com/pb1803/preflight) has CI outcome labels for PRs, likewise a different task.

## Data minimization
Raw data under `data/raw/` and models under `artifacts/` are ignored by Git. The staged local scan does not call any external service. The training workflow downloads only public licensed tabular data.


## Separate collection: merged PR review queue (unlabeled)

- Collected 2026-12-17 with the metadata-only collector.
- 45 cases total (15 each from pallets/flask, pytest-dev/pytest and fastapi/fastapi).
- Provenance: https://github.com/pb1803/patch-docket/actions/runs/50028035048
- Archive: https://github.com/pb1803/patch-docket/actions/runs/50028035048/artifacts/17101949628
- Explicitly **unlabeled**; no ML training or accuracy claims made from this queue.
- A merged PR, review status, and changed-file paths do not imply actual downstream impact. See [IMPACT_ANNOTATION.md](IMPACT_ANNOTATION.md).
