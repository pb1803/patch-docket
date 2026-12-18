# Patch Docket — Phase 4: local dashboard

## Implemented

- FastAPI service: GET /api/health and POST /api/scan, schema validation, actionable errors, origin enforcement, bounded concurrency, optional trusted model.
- React/TypeScript dashboard: responsive white/cream-blue UI, optional dark mode, real Git scan, evidence explorer, search/filter, test recommendations.
- React Flow dependency graph with pan/zoom, minimap, HEAD/index snapshots, call/import filters and node inspector.
- JSON report import/export, explicit synthetic demo and privacy/scope notices.
- GitHub PR workflow is opt-in via the patch-docket label. It uses read-only token permissions and produces a downloadable artifact. The PR's source is never executed.

## Setup (Windows PowerShell)

From the existing E:\resume\patch-docket\patch-docket directory:

```powershell
git pull origin main
.\.venv\Scripts\python.exe -m pip install -e ".[dev,web]"
cd web
npm install
cd ..
.\.venv\Scripts\python.exe scripts/run_dashboard.py
```

Open http://127.0.0.1:5173. The API is http://127.0.0.1:8765 and only binds to 127.0.0.1.

Node.js 20+ is needed for Vite; Node 22 LTS is recommended.

Alternative two terminals:

```powershell
.\.venv\Scripts\python.exe -m uvicorn patch_docket.api:app --host 127.0.0.1 --port 8765
```

```powershell
cd web
npm run dev
```

## Using the app

Stage changes in a Git repository first using git add. Input its absolute local folder path and select Run analysis. Explore file/structural results, call mismatches, dependency evidence and recommended tests. The code in the scanned project is never imported or executed.

The graph is focused to a manageable subset for responsive browsing. It shows source-level references, not observed execution.

Import an existing JSON report if no backend is available; click Export JSON to preserve the loaded report. The built-in demonstration is explicitly synthetic.

An optional local model file is loadable only after user confirmation, because joblib/pickle deserialization can execute code. Scores refer to historical weak SZZ labels and are not calibrated failure probabilities.

## Opt-in PR artifact

Create a GitHub label named patch-docket, then apply it to a pull request. The Opt-in PR impact report workflow analyzes the PR Git diff against its base without running project source code. It runs for labeled PRs (and subsequent synchronize/reopen events while the label is present). No write permissions or PR comments are requested. Download its JSON result in the Actions run.

## Language support

Any Git project: staged diff statistics and language identification. Detailed Python AST graphs, conservative JS/TS Tree-sitter graphs and bounded C++ free-function/header graphs require the languages extra. Other languages remain Git-only. Dynamic dispatch, tsconfig aliases and C++ macros/templates/overloads are not resolved.

## Verification

```powershell
.\.venv\Scripts\python.exe -m pytest -q
cd web
npm run build
```

CI runs backend tests on Windows/Linux and the frontend production build. No public deployment is claimed: a remote static site cannot directly scan a private local Git index without a separate local agent.


## One-click staged Git demo

Click **Generate real test project** in the dashboard. It creates a separate temporary Git repository, stages a deliberately broken Python signature, and automatically displays the real graph and call mismatch. Click **Apply fix & rescan** to stage the repaired caller and verify the warning disappears. No manual files, Git commands or test execution are needed to use this dashboard feature. See [live demo details](PHASE4_LIVE_DEMO.md).
