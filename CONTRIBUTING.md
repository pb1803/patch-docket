# Contributing to Patch Docket

Patch Docket accepts issues, reproducible bug reports, documentation improvements, conservative static-analysis patches and evaluation enhancements.

## Local development

Prerequisites: Python 3.10+, Node 20+, Git. On Windows PowerShell:

```powershell
git clone https://github.com/pb1803/patch-docket.git
cd patch-docket
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev,web,languages]"
python -m pytest -q
```


For frontend tests:

```bash
cd web
npm install
npm test
npm run build
```


For npm source CLI contract:

```bash
cd npm
npm test
npm pack --dry-run
```


## Engineering rules

- Prefer clear static evidence (filename, symbol, line, edge kind) over unsupported "will break" wording.
- Never execute code from arbitrary public GitHub repositories in the hosted explorer.
- Reject unsafe URLs and allow only the exact public GitHub API host for remote analysis.
- For ML changes, disclose training labels, splitting, model provenance, calibration, external validation, and abstention conditions. SZZ is a weak label; runtime CI failure is a different target.
- Add regression cases for changed language adapters, platform-specific Git behavior and API security.
- Keep Python, React/TypeScript and npm tests green on supported platforms.
- Do not commit secrets, private repositories, unchecked joblib files or large raw training datasets.

## Pull requests

Describe the user-facing change, affected interfaces, evidence or tests executed, limitations and screenshots for visible UI changes. Keep the landing CLI-first with a clean, readable public explorer.

See [SECURITY.md](SECURITY.md) for vulnerability reporting and [MODEL_CARD.md](docs/MODEL_CARD.md) for scientific constraints.
