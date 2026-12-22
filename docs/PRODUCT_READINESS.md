# Patch Docket — product handoff and release readiness

## Frontend workflow (public GitHub)

1. Enter `https://github.com/owner/repository` on the landing page.
2. The API validates the repository root URL, permits only public github.com and requests GitHub's official metadata endpoints.
3. The backend reads a **bounded** default-branch file tree, manifests and a sample of up to five recent commits.
4. The report displays a folder-based architecture overview, observed technologies and languages, recent commit messages and metadata-based review indicators.
5. A clear **NOT VERIFIED** state explains that builds, runtime failures, CI checks, vulnerabilities and full historical changes have not been examined.

**Limitations:** architecture is inferred from directory/manifests, not a fully computed service graph; commit review priority is not the trained SZZ model. GitHub public API limits and large/partial trees affect completeness. 'Any repository' support is best-effort, not a claim of perfect coverage.

## Local engine (full source-level change impact)

Current installed Python entry point: `patch-docket scan --repo . --format text`, after staging work with Git.

From your existing checkout:

```powershell
git pull origin main
.\.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev,web,languages]"
python scripts/run_dashboard.py
```

Local dashboard opens at `http://127.0.0.1:5173`. Use **Local analysis** to reach advanced staged-code reports.

## Model

The histogram gradient boosting model was trained and evaluated against SZZ weak labels (360,463 historical commits from 48 repositories); original repository-disjoint test ROC-AUC 0.8069, AP 0.4071, F1 0.4359. Training and model file provenance are stored in GitHub Actions model artifacts. It is **not** loaded by the public Vercel endpoint and not calibrated as a runtime-failure probability. Optional local inference requires a trusted joblib model artifact.

Do not train until a metric target and independent unseen-project evaluation demonstrate that additional training actually helps. The next useful science work is new labels/observed test outcomes, feature/temporal drift and calibration on fresh repos, not merely longer fitting.

## npm distribution

The `npm/` candidate provides two simple commands *after publication*: `npx patch-docket-cli` for staged Git statistics and `npx patch-docket-cli owner/repo` for a public repo snapshot. It does not bundle Python/Tree-sitter. Tests and `npm pack --dry-run` are automated. Publication needs npm login or trusted publishing and verification of namespace ownership. No registry publication is claimed.

## Testing and evidence

- GitHub `CI`: Python Windows/Linux, API, static adapters and React interaction/build checks.
- GitHub `Evals`: static positive/negative fixture cases, invalid public URL rejections, review-level checks and stored JSON report; **synthetic** not production accuracy.
- GitHub `npm package acceptance`: Node test and pack smoke.
- Historical ML: repo-disjoint SZZ labels, subgroup audits and feature parity reports.
- Browser deployed on Vercel: independent static frontend and Node public API. Locally staged source never leaves the laptop by default.

## Remaining gates before claiming production-grade analysis

- Independently reviewed real-world bug/call-graph labels and measured precision/recall.
- Observed test/build failures correlated to historical commits; readiness checks must be a distinct test-runner pipeline.
- Verified publishing to npm and clean consumer installation.
- Full end-to-end API rate-limit/large-repo smoke tests under actual hosted limits.
- Privacy/security and performance review of live deployed services.

## 2026-12-22 — verified end-stage expansion

- Deployed a Vercel public repository explorer with a minimal **CLI-first landing page**. The first screen offers `npm install -g github:pb1803/patch-docket` and copyable `patch-docket scan` / `patch-docket architecture` commands.
- The browser now samples real source imports (file path, line) and renders a React Flow architecture diagram. Whole tracked static source architecture is available locally through the Python CLI, bounded by existing read limits.
- GitHub commit reports include actual check-run names, conclusions and links (when accessible), distinct from patch-size review heuristics.
- The original trained SZZ gradient boosting model is now deployed as a portable JavaScript scorer, verified against the original trained model in 256 parity cases with maximum absolute error 0. This is not a calibrated probability of failure.
- Live external integration verified on `psf/requests` (37 observed import edges) and `pallets/flask` (60 observed import edges), both returning GitHub check evidence and model results: https://github.com/pb1803/patch-docket/actions/runs/50996723224.
- The npm CLI package acceptance workflow passed. The GitHub-source install works with a one-line command; actual registry publishing is withheld until npm owner authentication and package-name authorization.

### Do not overstate

Import graphs are static and may not represent runtime services. GitHub check conclusions are observed upstream checks, not full test execution by Patch Docket. Experimental SZZ ranking is not a confirmed bug classifier. External endpoint validation is **not** independently annotated downstream bug ground truth.

### Remaining external release actions

1. The npm account owner publishes the verified package from `npm/` with an npm login, 2FA or trusted publishing; no npm credentials are present in the repository.
2. Human-reviewed and independently labeled actual-breakage evaluation remains required before calling the model a production failure predictor.
3. Monorepo-scale and broader multi-ecosystem accuracy/performance/security validation are still research/engineering work and must be reported transparently.

## Final external evaluation and deployment note (2026-12-22)

The deployed model is a Vercel Function at [model status](https://patch-docket.vercel.app/api/model/score), with 256-case exact numerical parity. It does **not** require a Render service to stay awake. Render free web services idle-spin-down; duplicating a working Vercel serverless inference API on Render free would make the requested availability worse.

The new independent [CI-outcome proxy experiment](EXTERNAL_CI_EVAL.md) is complete: 33 scored commits from four external repositories; ROC-AUC 0.4596 and F1 0.0 at the original SZZ threshold. Thus model serving and engineering validations are complete, but strong real-world predictive validity is **not** established. Keep the model research-only and keep actual upstream CI results separate from its rankings. No scientific metric is claimed for human-adjudicated defects without such data.

The [README](../README.md) has been consolidated into a single release guide with accessible SVG overview and architecture images, installation, demonstrations, CI, limitations and the exact deployed URLs. Actual npm registry publication still requires owner authentication.
