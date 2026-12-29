<div align="center">

# Patch Docket

**Understand changes before they ship.**

Local-first, evidence-driven change impact analysis plus a hosted public GitHub repository explorer.

[**Launch website**](https://patch-docket.vercel.app) · [**CLI install**](#quick-start--cli) · [**Model & evaluations**](#model--evaluation-evidence) · [**Architecture**](#system-architecture) · [**Documentation**](docs/PRODUCT_READINESS.md)

[![CI](https://github.com/pb1803/patch-docket/actions/workflows/ci.yml/badge.svg)](https://github.com/pb1803/patch-docket/actions/workflows/ci.yml)
[![Evals](https://github.com/pb1803/patch-docket/actions/workflows/evals.yml/badge.svg)](https://github.com/pb1803/patch-docket/actions/workflows/evals.yml)
[![npm source-install tests](https://github.com/pb1803/patch-docket/actions/workflows/npm-package.yml/badge.svg)](https://github.com/pb1803/patch-docket/actions/workflows/npm-package.yml)
![License MIT](https://img.shields.io/badge/license-MIT-blue)
![Node 20+](https://img.shields.io/badge/Node-20%2B-3c4d85)

<img src="docs/assets/hero.svg" alt="Illustrated product overview showing Patch Docket terminal analysis and public repository explorer" width="100%"/>

*Product illustration; not an unverified screenshot.*

</div>

## What is Patch Docket?

Patch Docket combines two complementary workflows:

| | **CLI / local analysis** | **Hosted GitHub explorer** |
|---|---|---|
| Input | Your local Git repository and staged changes | A public GitHub repository URL |
| Output | Changed symbols, potentially affected callers, test suggestions, static graph | Source structure, sampled import graph, recent commits, observed CI checks, experimental model rank |
| Analysis | Python AST; JS/TS and limited C++ Tree-sitter adapters | GitHub API metadata plus bounded source reads |
| Execution of analyzed code | Never | Never |
| Runs | On your machine | On Vercel, on demand |
| Limitations | Dynamic dispatch, aliases, C++ templates/macros/overloads | Bounded file/commit sample; not a complete runtime topology |

**This is a code-review assistance tool, not a certified defect detector.** An observed failing check is genuine upstream CI evidence; a static dependency is syntactic evidence; an ML score is a research review-ranking signal. None guarantees correctness.

## Quick start — CLI

**Option 1: install the published npm CLI.** The registry package is `patch-docket-cli`; its executable command is `patch-docket`:

```bash
npm install -g patch-docket-cli@0.6.1
```

Run it in a Git repository after staging changes:

```bash
git add path/to/file
patch-docket scan
```

Explore public repository metadata from your terminal:

```bash
patch-docket psf/requests
```

Print all commands:

```bash
patch-docket --help
```

> For a GitHub-source alternative, run `npm install -g github:pb1803/patch-docket`. The standalone Node CLI has zero third-party runtime dependencies. Without the Python engine it displays Git change statistics; **full source-symbol analysis requires the Python package** in the current environment. The command transparently detects the engine when available.

**Option 2: unlock Python/JavaScript/TypeScript/C++ source-level analysis.**

On Windows PowerShell:

```powershell
git clone https://github.com/pb1803/patch-docket.git
cd patch-docket
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev,web,languages]"
python -m patch_docket scan --repo . --format text
```

On Linux/macOS, activate with `source .venv/bin/activate`.

Generate an entire supported-language tracked source graph **even when nothing is staged**:

```bash
patch-docket architecture
python -m patch_docket architecture --repo . --format mermaid --output architecture.mmd
```

This command reads tracked source from the local Git index, subject to the source-size and repository-size caps. Mermaid is a static, editable export—not a verified runtime service diagram.

## Repository intelligence v2 (development branch)

The ongoing GitHub source now adds a side-by-side CLI/public-repository landing, 5/10 commit selection and explicitly paged deeper history, observed check-run/status evidence, a typed source/manifest/Compose architecture graph with source links and editable Mermaid export, a newcomer guide, and grounded activity/CI charts.

The local Python engine also supports private opt-in feedback records. A separate controlled CI-outcome candidate training pipeline has repository-disjoint gates and **does not** retrain or promote a model from its own predictions.

See [the implementation checklist](docs/REPOSITORY_INTELLIGENCE_PLAN.md) and [continual-learning safeguards](docs/CONTINUOUS_LEARNING.md). The npm source candidate has advanced to **0.6.2**, but the website intentionally continues to advertise published **0.6.1** until the account owner publishes and verifies the next package.

These source features require successful CI and deployed integration checks before a release claim.
## Public web explorer

**Website:** https://patch-docket.vercel.app

Paste `https://github.com/psf/requests`, `https://github.com/pallets/flask`, or another public repository URL.

The site:
1. Identifies folder structure, manifests, and inferred technologies.
2. Retrieves a bounded sample of source files and visualizes **observed import edges** (with line evidence).
3. Displays recent commit summaries and changed-file statistics.
4. Reads actual GitHub check-run conclusions for the newest commits, where available.
5. Uses the deployed model for **experimental SZZ risk ranking** when sufficient diff features exist, and abstains otherwise.

The explorer **does not** clone and execute arbitrary repositories, run their test suites, prove that commits are error-free, or reconstruct every runtime service. GitHub API rate limits may affect results.

## System architecture

<img src="docs/assets/architecture.svg" alt="Patch Docket architecture showing public Vercel functions and a separate local Python and npm CLI analysis pipeline" width="100%"/>

**Hosted path:** React/Vite frontend → Vercel Functions → GitHub public API → sampled repository/commit/CI evidence and portable model inference.

**Local path:** npm CLI → Git index/Git history → Python AST and optional Tree-sitter adapters → changed symbols, reverse dependency traversal and test suggestions.

The deployed research model is a **portable JSON histogram-gradient-boosting ensemble**, exported from the original trained scikit-learn artifact. It does not depend on a permanently running Python model container.

## Model & evaluation evidence

### Original held-out research baseline

Source: [Model results and data provenance](docs/RESULTS.md).

| Metric | Held-out value |
|---|---:|
| Historical commits / repositories | 360,463 / 48 |
| Repository-disjoint test rows | 40,646 |
| ROC-AUC | 0.806914 |
| Average precision | 0.407085 |
| Precision / recall | 0.368359 / 0.533774 |
| F1 | 0.435901 |
| Label | SZZ heuristic bug-inducing commit **(weak label)** |

The model was selected using the validation set and evaluated on repositories absent from training and validation. **These metrics are not accuracy estimates for actual runtime failures or an arbitrary current pull request.**

### Independent external CI-outcome result — important limitation

In a separate [external CI proxy evaluation](docs/EXTERNAL_CI_EVAL.md), **40 recent commits** across four independent projects were examined, of which **33** had both a completed observed GitHub check outcome and complete model features. Against this **different CI-outcome proxy target**, the historical SZZ model measured **ROC-AUC 0.4596 and F1 0.0** at its original SZZ validation threshold. This is **negative evidence** for its use as a CI failure predictor. The website must therefore treat model ranks as optional research context, and **never** conclude that a commit is safe or unsafe solely from this score.

### Deployment and real-repository integration

- The deployed portable model passed **256 exact scoring parity cases** against its original training artifact; maximum absolute error was **0**.
- [Model status endpoint](https://patch-docket.vercel.app/api/model/score) exposes provenance and parity status. POSTing the seven documented Git features returns the research score.
- [External live service acceptance](https://github.com/pb1803/patch-docket/actions/runs/50996723224) verified Requests and Flask: **37 and 60 sampled source import edges** respectively, real upstream CI states and model output.
- [Cross-language/synthetic engineering evaluations](docs/EVALS.md) cover before/after staged breakage and repairs, GitHub-input validation, frontend behavior, and code-graph regressions.
- [External CI-outcome proxy evaluation](.github/workflows/external-ci-evaluation.yml) samples independent repositories, computes labeled outcome metrics *only when both classes exist*, and reports missing check data and feature abstentions.

**Research boundaries:** GitHub CI failures are not confirmed bug-introduction ground truth; SZZ labels are noisy; independent human-adjudicated production impact precision/recall is not established. The system will not claim a "perfectly trained" model.

## Local dashboard

The full local development dashboard shows changed symbols, impact paths, argument mismatches, suggested tests and a dependency graph.

```powershell
.\.venv\Scripts\Activate.ps1
python scripts/run_dashboard.py
```

Open http://127.0.0.1:5173 and select **Local analysis**. Use the guided **Generate real test project** and **Apply fix & rescan** buttons for a controlled, repeatable demonstration.

For a separate direct CLI demo:

```bash
python scripts/phase4_demo.py prepare
python scripts/phase4_demo.py fix
```

Other staged scenarios:

```bash
python scripts/phase5_ts_demo.py prepare
python scripts/phase5_cpp_demo.py prepare
```

The demos create dedicated Git fixtures and do not modify your real projects.

## API examples

The public inference endpoint scores a **feature vector**, not a GitHub URL:

```bash
curl -X POST https://patch-docket.vercel.app/api/model/score \
  -H "Content-Type: application/json" \
  -d '{"features":{"nfiles":3,"la":40,"ld":17,"hunks":5,"ndirs":2,"nexts":2,"test_ratio":0.333333}}'
```

Public explorer endpoint:

```bash
curl -X POST https://patch-docket.vercel.app/api/public/analyze \
  -H "Content-Type: application/json" \
  -d '{"repository_url":"psf/requests","recent_commits":3}'
```

Responses state their scope, evidence and limitations. Inference is not a runtime-failure probability.

## Development, testing and deployment

```bash
python -m pip install -e ".[dev,web,languages]"
python -m pytest -q

cd web
npm install
npm test
npm run build
```

CI checks Windows/Linux Python tests, frontend tests/build, packaging, npm source install and external analysis workflows. See [GitHub Actions](https://github.com/pb1803/patch-docket/actions).

**Production hosting:** The website and model endpoint run on **Vercel**. Neither requires an always-on Render worker. Vercel Functions activate per request and are not Render free web services that spin down after inactivity. They remain subject to platform limits, availability and usage quotas.

**Render:** A separate Render service is not provisioned because it would duplicate the already deployed inference service; a free Render service would also have idle spin-down. If a persistent Python API is needed later, choose an appropriate always-on paid service with an explicit budget and deploy only after securing/isolating repository access. No artificial keep-alive pings are configured.

For a complete release checklist, model scope and hosting boundaries see [Deployment](docs/DEPLOYMENT.md), [Product readiness](docs/PRODUCT_READINESS.md), [External CI evaluation](docs/EXTERNAL_CI_EVAL.md), [Evaluations](docs/EVALS.md), and [Roadmap](ROADMAP.md).

## Repository structure

```text
src/patch_docket/      # Python CLI, Git readers, static graph and model utilities
web/src/               # React landing, local dashboard, visual graphs
web/api/               # Vercel public explorer and model inference
web/model/             # Portable, provenance-checked SZZ model JSON
npm/                   # Zero-dependency Node CLI package candidate
scripts/               # Demonstrations, external eval and local launcher
tests/                 # Python integration and regression tests
docs/assets/           # Accessible README SVG diagrams
.github/workflows/     # CI, model parity, external evals, packaging
```

## License and acknowledgments

MIT — see [LICENSE](LICENSE).

Historical defect dataset details, licensing and provenance are in [RESULTS.md](docs/RESULTS.md). Built with Python, scikit-learn, Tree-sitter, React, React Flow, Vite, GitHub Actions and Vercel.

---

<div align="center"><strong>Evidence before confidence.</strong><br/><sub>Source-level references and CI outcomes support better reviews; they do not replace testing, human judgment or release gates.</sub></div>
