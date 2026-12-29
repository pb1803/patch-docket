# Repository intelligence — implementation and acceptance checklist

Updated: 2026-12-29. **Checked means implemented in the repository, not a guarantee of production-grade accuracy.** A new version must pass CI and external smoke before release.

## Product workflows

- [x] Two-column responsive landing: CLI on the left, public GitHub exploration on the right.
- [x] Verified published npm v0.6.1 install command remains visible and copyable.
- [x] Public repository URL validation; only public GitHub API endpoints are contacted.
- [x] Last 5 / last 10 commit selection and matching API validation.
- [x] Paged history beyond 10 commits, 10 records per explicit user request, up to a bounded 1,000 pages.
- [x] Each selected commit includes actual check-run evidence when available; legacy commit status fallback is supported.
- [x] Confirmed CI outcomes, patch heuristics and SZZ research ranking appear as separate evidence.
- [x] Explicit model abstention when GitHub patch features are incomplete.
- [x] CI state summary, language-file distribution and sampled commit-size chart.
- [ ] Durable automatic all-history indexing with persistent progress/cancellation and resumable state. Current page-by-page browsing is usable but **not** a persistent background scan.

## Evidence-backed architecture, not decorative flowcharts

- [x] Real tracked components and monorepo-aware grouping (`apps/web`, `apps/api`, etc.).
- [x] Typed nodes for source components, manifests, Docker/Compose services, database schema files and observed route declarations.
- [x] Typed relationships for cross-component imports, manifest containment, declared Compose dependencies and route declarations.
- [x] Source path, line and extraction method on every relationship.
- [x] Conservative manifest-content parsing: names, package scripts, dependency/framework clues.
- [x] Sampled Python/JS route-declaration detection; clearly distinguished from verified runtime registration.
- [x] Interactive React Flow diagram with zoom, pan, filtering, node evidence inspector and source links.
- [x] Downloadable editable Mermaid architecture source.
- [x] Newcomer-oriented guide, linked manifests/configuration and clear coverage/limitation labels.
- [x] Synthetic architecture regression fixtures and live source graph checks on Requests/Flask.
- [ ] Complete AST/Tree-sitter import coverage of every public source file: hosted scanning is deliberately bounded.
- [ ] ELK-based layout, manual group collapse and PNG/SVG download beyond current editable Mermaid export.
- [ ] Independent, human-labeled service-topology accuracy benchmark across diverse ecosystems. Current tests validate observed source evidence, not runtime dependency truth.

## Local CLI and ML

- [x] Offline local Git overview with bounded terminal output.
- [x] Full Python, JS/TS and bounded C++ analysis via locally installed Python engine.
- [x] Opt-in numeric-only deployed SZZ scoring through `scan --ml`, with network timeout and local fallback.
- [x] Explicit local finding feedback (`feedback add`/`feedback summary`), ignored by Git and **not used as unreviewed training labels**.
- [x] Weekly GitHub Actions collection/evaluation of observed upstream CI proxy outcomes.
- [x] Cohort merger with SHA deduplication, conflict exclusion and dataset provenance.
- [x] Separate CI-outcome training candidates with minimum-label, multi-repository and held-out evaluation gates; candidate artifacts require human review.
- [x] No automatic replacement of deployed SZZ baseline from candidate scores or self-generated predictions.
- [ ] A scientifically justified, independently validated new model that accurately predicts real defects. The existing SZZ model's external CI proxy ROC-AUC was about 0.46, so claims of precision would be misleading.
- [ ] Full unattended continuous learning and automatic production promotion. These are intentionally blocked until trusted, reviewed labels and robust drift/evaluation evidence exist.

## Deployment, security and release

- [x] Vercel-hosted public explorer and portable SZZ model (no Render sleep dependency).
- [x] GitHub API credentials supported **server-side only** via `GITHUB_TOKEN` or `PATCH_DOCKET_GITHUB_TOKEN` when configured; not needed for initial public repo demos.
- [x] Bounded file samples, max page and per-request commit count, no execution of untrusted public repository source.
- [x] GitHub Actions CI and unit/evaluation workflows for incremental changes.
- [ ] Authenticated durable job queue, caching with provider budgets, tenant-specific rate limiting and background cancellations.
- [ ] Independent load/performance/security assessment at monorepo scale.
- [ ] npm registry v0.6.2 publication from the owner's npm account; v0.6.1 remains the last confirmed published release until then.
- [ ] Final v0.6.2 clean-install check after authenticated publication.

## Testing

```powershell
git pull --ff-only origin main
.\.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev,web,languages]"
python -m pytest -q
cd web
npm install
npm test
npm run build
cd ..
cd npm
npm test
npm pack --dry-run
```

Run the local dashboard with `python scripts/run_dashboard.py`, or test the deployed site at https://patch-docket.vercel.app. Enter `psf/requests` and `pallets/flask`; select 5, 10, then paginated history and inspect the architecture's source evidence.

**Known API constraint:** Without an authorized server-side GitHub token, public GitHub rate limits can stop large analyses. Do not put tokens in this repository, npm package or browser bundle.
