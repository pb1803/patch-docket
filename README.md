# Patch Docket

**Evidence-driven Git code-change analysis.** Local-first staged Git analysis with Python AST, Tree-sitter JavaScript/TypeScript, and a bounded C++ header/free-function dependency graph.

> **Implemented:** Python, JS/JSX/TS/TSX, and limited C++ syntax-level dependency analysis; FastAPI, React/TypeScript dashboard, staged Git scans, JSON reports, and experimental SZZ risk ranking. Dynamic calls, package aliases and C++ macros/templates/overloads remain unresolved. Scores are not probabilities of runtime failure.

## Public repository explorer — hosted preview

**Public website:** https://patch-docket.vercel.app

Paste a GitHub repository root URL. The explorer reads the public repository tree and samples up to five recent commits, presenting folder/manifest-inferred architecture, changed-file statistics and transparent review-priority heuristics. It never runs third-party source or claims that the repository is bug-free.

The hosted public explorer uses a dedicated Vercel serverless function. The detailed Python/Tree-sitter staged-index scanner is intentionally **local only** and is not deployed as a remote code-execution service.

## Node npm package candidate

The package source is in `npm/`, with the proposed package name `patch-docket-cli`. This is a **standalone zero-dependency Node metadata CLI** (not the Python analyzer). The proposed simple usage, **after npm publication**, is:

```bash
npx patch-docket-cli
npx patch-docket-cli psf/requests
```

The npm acceptance workflow tests and packs the candidate. Actual npm registry publication requires authorized npm ownership/2FA or configuring trusted publishing. The name is not verified as available. See `npm/README.md` and `docs/PRODUCT_READINESS.md`.

## End-stage evaluation

The repeatable evaluation gate `python -m patch_docket.eval_suite` produces an explicitly labeled synthetic static-graph and public-input report in `artifacts/evals/latest.json`. It does not claim real-world impact precision; independent source labels and runtime test observations remain unfinished. See `docs/EVALS.md`.
## Resume release: CLI + public explorer + deployed research model

**Public app:** https://patch-docket.vercel.app

### CLI first (copyable from the landing page)

```powershell
npm install -g github:pb1803/patch-docket
patch-docket scan
patch-docket psf/requests
```

This source installation works **without npm registry publication** and requires Node.js 20+. The lightweight npm CLI shows Git metadata by itself, and automatically uses the locally installed Python analyzer for full staged impact when available.

To inspect an entire tracked source dependency graph (not merely staged changes):

```powershell
patch-docket architecture
python -m patch_docket architecture --repo . --format mermaid --output architecture.mmd
```

The architecture command needs the Python package installed in the active environment. It reads all supported-language Git-index blobs within the existing file-size and file-count caps. The graph is static: it does not prove runtime service topology or resolve all C++/dynamic-language constructs.

### Browser explorer

Paste a public GitHub repository URL. The hosted app displays directory/manifest structure, sampled source-import dependency edges with line evidence, a visual graph, recent commits and observed GitHub Actions check conclusions. The trained model's experimental SZZ ranking is shown separately when all needed diff features are present; otherwise it abstains. No arbitrary repo code is run.

### Deployed ML and external verification

The original historical histogram gradient boosting model was exported from GitHub Actions run 50027655594 to a portable JS tree ensemble. All 256 cross-model parity cases matched exactly (max absolute error 0). The hosted inference service is `https://patch-docket.vercel.app/api/model/score`, and its GET status was independently confirmed as deployed.

[Live external acceptance](https://github.com/pb1803/patch-docket/actions/runs/50996723224) tested two independent repositories: `psf/requests` (37 sampled source import edges) and `pallets/flask` (60 sampled edges), each with three recent commits, observed GitHub check evidence and valid deployed model results. This is a verified **integration contract**, not measured real-world failure-detection accuracy.

**Scientific boundary:** Training used 360,463 historical commits and repository-disjoint SZZ weak labels. No general precision/recall for observed runtime breakage, perfect repository analysis or complete unbounded architecture is claimed.

**Registry publication:** `npm/` is tested and package-ready, but `patch-docket-cli` is not yet published to npm. First publication requires the npm account owner to authenticate and approve 2FA or configure a trusted publishing identity.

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
python -m pip install -e ".[dev,web,languages]"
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

### Scan staged changes and trace affected callers

From any Git repository:

```bash
git add .
patch-docket scan --repo . --format text
patch-docket scan --repo . --format json --output impact.json
patch-docket scan --repo . --max-hops 4 --no-graph
patch-docket scan --repo . --model /path/to/artifacts/risk_model.joblib
```

The default format is JSON for tooling; use `--format text` for a readable report. `--output` always saves structured JSON. Analysis uses the **Git index** (staged files) and the last committed **HEAD** revision, not unstaged working-tree edits. It reads source as text, never imports project modules or executes project tests.

The report identifies changes to Python functions, async functions, methods, classes, imports, and module-level AST. Alias-resolved Python calls form `static_call_reference` edges; imported modules form more conservative `potential_module_dependency` edges. Reverse traversal produces short evidence paths, candidate test files, JSON graph nodes/edges, and a separate deterministic review-priority indicator. Statically resolvable calls are also checked for newly missing required parameters when a staged declaration's calling contract changes. Decorated functions or argument unpacking are conservatively excluded from mismatch claims. **No identified dependency implies a confirmed breakage.**

Only run ML models created/trusted by you: joblib uses pickle deserialization. If no trained model is available, deterministic impact analysis still works. See [CHANGE_IMPACT.md](docs/CHANGE_IMPACT.md).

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

Developer's local Git index (staged diff) + last committed HEAD
  -> safe Git blob reader (no worktree evaluation)
  -> Python AST symbol/contract/module comparison
  -> alias-resolved call edges + module import edges
  -> reverse BFS, evidence chain, affected files and suggested tests
  -> JSON/text graph report and heuristic review-priority
  -> optional ML feature vector and SZZ-risk score (separate output)

Phase 4 is implemented. Phase 5 provides initial JS/TS and bounded C++ analyzers and a verified build candidate; external impact accuracy and public tagged release are still pending.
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


### Download a real generated example

GitHub Actions → **Demonstrate staged change impact** creates a temporary Git repository, makes a staged incompatible signature change, and exports the resulting complete JSON dependency report. This demonstration does **not** run any changed application code or claim an observed defect. Run the same example locally:

```bash
python scripts/demo_impact.py --output artifacts/demo_impact.json
```

See the [demo workflow](.github/workflows/demo.yml) and [Python graph contract](docs/CHANGE_IMPACT.md).


## Phase 3 — graph quality and real-source performance

The static dependency analyzer now includes a small, hand-authored **14-case graph regression benchmark** and a separate automated workflow that scans **real public repositories** (Flask, pytest, FastAPI). These answer different questions:

- **Gold fixture suite:** checks whether the engine resolves a precisely specified syntactic call edge, with explicit expected edges and negatives. This is a developer regression test, **not measured accuracy on real code**.
- **Real repository benchmark:** records the checked-out repository SHA, Python files, AST parse problems, syntactic calls, resolved call edges, graph size, and reading/parsing/build times. **Graph coverage is not precision/recall, test coverage, a runtime failure prediction, or measured impact accuracy.**

Run the fixture suite:

```bash
python -m patch_docket.evaluate --fail-on-mismatch --output artifacts/graph_gold_metrics.json
```

Run the graph performance benchmark on a locally cloned *clean* Python project:

```bash
python -m patch_docket.benchmark --repo /path/to/python-project --output artifacts/local_graph_benchmark.json
```

For public benchmark artifacts go to **Actions → Public Python graph performance benchmark**. Its workflow downloads public repositories in an isolated GitHub runner, never imports their code, and records exact commit IDs. See [Phase 3 evaluation protocol](docs/PHASE3_EVALUATION.md).


## Full five-phase checklist

The maintained implementation checklist is [ROADMAP.md](ROADMAP.md). Phases 1 and 2 are complete; Phase 3 has ongoing research validation; Phase 4 is implemented; Phase 5 language adapters and build artifacts exist; publication and independent accuracy validation remain. The source-inspected Phase 3 audit and synthetic staged experiments are documented in [docs/PUBLIC_SOURCE_AUDIT.md](docs/PUBLIC_SOURCE_AUDIT.md).


### Model subgroup audit

The training workflow now additionally exports `model_subgroups_and_feature_shift.json` with held-out-repository metrics, reliability bins, and (when GitHub PR metadata is available) a **partial, unlabeled** domain-shift comparison. Missing PR hunk counts are not guessed. See [model subgroup audit](docs/MODEL_SUBGROUP_AUDIT.md).

### Latest verified Phase 3 results

Read [Phase 3 measured results](docs/PHASE3_RESULTS_2026-12-18.md): 66 green tests on both platforms, pinned public code reference and reversible staged-index audit, full-graph timing/memory figures, and separate held-out SZZ subgroup/PR-feature-shift diagnostics. The actual real-world change-impact precision/recall assessment remains open.


## Cross-stack support and extended Phase 3

**Target: any Git repository, but not all AST languages are implemented.** Git feature scanning works on mixed Python, JS/TS, Java, C/C++, Go and Rust changes; detailed code-dependency resolution currently requires Python. The report exposes language support limits explicitly.

[Capability matrix, Phase 3 evidence and research limitations](docs/STACK_SUPPORT_AND_PHASE3.md).

The training workflow optionally compares Random Forest with the existing histogram gradient boosting, logistic, and dummy baselines, always selecting against the validation split only. The public-source benchmark generates an **unlabeled independent review queue**, not fabricated impact scores.


### Phase 3: published real bug and upstream feature evaluation

[Read the full measured Phase 3 evidence and limitations](docs/PHASE3_HISTORICAL_VALIDATION.md). We registered 954 published historical real-bug records (BugsInPy Python and BugsJS JavaScript), statically replayed 39 independent historical Python fix patches (3/16 FastAPI, 22/23 Black cases had a published revealing test suggested), and matched all seven Git feature fields to the publisher's actual historical values on 40 Go commits. These results are NOT general-purpose failure precision. Symbol-level analysis now includes Python, JavaScript/TypeScript and bounded C++, while Git change features cover other stacks.

## Phase 4 — Local browser dashboard

Patch Docket now includes a responsive React/TypeScript dashboard (clean white/cream/blue UI with optional dark mode), interactive dependency graph, impacted-file evidence, possible argument mismatch list, relevant tests, and JSON import/export. It communicates with a loopback-only FastAPI service and never runs imported application code.

**One-time setup (Windows PowerShell, from repository root):**

```powershell
git pull origin main
.\.venv\Scripts\python.exe -m pip install -e ".[dev,web]"
cd web
npm install
cd ..
```

**Start the dashboard:**

```powershell
.\.venv\Scripts\python.exe scripts/run_dashboard.py
```

Then visit **http://127.0.0.1:5173**. Node.js 20+ is required; Node 22 LTS recommended. For standalone API, run `.\.venv\Scripts\python.exe -m uvicorn patch_docket.api:app --host 127.0.0.1 --port 8765`.

JSON imports are validated before display and the example report is clearly marked synthetic. A trusted joblib model is optional; no model is automatically deserialized.

**Opt-in GitHub PR evidence:** add the `patch-docket` label to a PR to activate a read-only workflow that produces a JSON artifact. It does not execute PR code, write PR comments or block merges based on uncalibrated risk signals.

[Phase 4 setup, features, privacy and operation](docs/PHASE4_DASHBOARD.md). The UI is **local**, not publicly hosted; a Vercel website cannot access your local staged Git index without a separate authorized agent.

### No-setup live Git demo

After `git pull origin main`, refresh your running dashboard at http://127.0.0.1:5173 and click **Generate real test project**. Patch Docket creates a separate local Git repo, stages a real broken function-signature change, scans it and displays the actual impact evidence. Click **Apply fix & rescan** to stage the corrected caller and see the mismatch disappear. No manual file creation is needed.

CLI alternative (also proves the controlled pytest failure and repair):

```powershell
.\.venv\Scripts\python.exe scripts/phase4_demo.py prepare
.\.venv\Scripts\python.exe scripts/phase4_demo.py fix
```

Full instructions: [One-click live acceptance demo](docs/PHASE4_LIVE_DEMO.md). CI uploads real before/after JSON artifacts.

## Phase 5 — Cross-language impact

Patch Docket v0.5.0 adds conservative Tree-sitter JS/TS resolution and bounded C++ free-function and local-header graph support. These are syntax-level references, not confirmed runtime call targets.

Upgrade your existing Windows checkout after pulling:

    .\.venv\Scripts\python.exe -m pip install -e ".[dev,web,languages]"

Create a real staged TypeScript missing-argument example (separate sibling Git repository):

    .\.venv\Scripts\python.exe scripts/phase5_ts_demo.py prepare
    .\.venv\Scripts\python.exe scripts/phase5_ts_demo.py fix

Import each generated JSON report or scan the sibling demo folder in the local dashboard. The TypeScript files are never executed.

An equivalent conservative **C++ header/function** demo is available:

    .\.venv\Scripts\python.exe scripts/phase5_cpp_demo.py prepare
    .\.venv\Scripts\python.exe scripts/phase5_cpp_demo.py fix

It creates the separate sibling folder `patch-docket-cpp-demo` and outputs real static before/after JSON reports without compiling or running the C++ code.

[Language support, limitations, release preparation and portfolio proof](docs/PHASE5_RELEASE.md). The version 0.5.0 wheel and web assets are available as GitHub Actions build artifacts; a public tagged release has not yet been published.
