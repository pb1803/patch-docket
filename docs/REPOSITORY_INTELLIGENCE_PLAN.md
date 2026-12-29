# Repository intelligence implementation plan

## Completed in first increment
- [x] Select last 5 or last 10 commits from public explorer.
- [x] Validate selected commit count in API rather than silently clamping it.
- [x] Request available GitHub check runs for each selected commit.
- [x] Correct stale npm landing copy.

## Next: credible system architecture
- [ ] Extract executable/service entrypoints from package scripts, framework route declarations and deployment manifests.
- [ ] Extract package/module relationships with AST/Tree-sitter, and infrastructure relationships from Docker Compose and workflows.
- [ ] Represent typed components (frontend, API, worker, DB, package, external service) and typed edges (static import, declared dependency, observed call, declared service connection, inference).
- [ ] Attach source path, line, extraction method, confidence and coverage to every edge. Never fabricate runtime connections.
- [ ] Render grouped, navigable React Flow architecture using ELK layout, search, filters, evidence side panel, export and meaningful empty/partial states.
- [ ] Build concise newcomer explanations grounded in manifests, READMEs and discovered entrypoints. Optional LLM summarization must cite evidence.
- [ ] Evaluate extracted graphs against manually reviewed Python, JS/TS and polyglot repositories.

## Commit analysis and scalability
- [ ] Implement all-commit analysis as a paginated asynchronous job with persisted progress, cancellation, quota/rate limits and per-repo budgets.
- [ ] Query both check-runs and commit statuses; distinguish failing, passing, pending, missing and inaccessible.
- [ ] Handle large commits, truncated trees, missing patch data, rename paths and explicit abstention.
- [ ] Separate confirmed CI observations, deterministic static findings and experimental ML ranks.

## ML and CLI
- [ ] Unify npm/Python CLI command contracts, ensure offline local analysis is always useful.
- [ ] Test optional remote ML feature-only inference with explicit opt-in, timeout and offline fallback.
- [ ] Collect explicit developer feedback with provenance and privacy controls.
- [ ] Version feedback datasets and train candidates; require independent repository-disjoint and temporal evaluation before deployment.
- [ ] Do not train automatically on self-generated predictions or describe the current SZZ ranker as a reliable CI-failure predictor.

## Security, credentials, deployment
Public GitHub repositories can be read without a user token. Unauthenticated GitHub REST API limits make large scans impractical. For production use a server-side least-privilege GitHub App installation token or a narrowly scoped fine-grained token, stored in Vercel environment variables. Never commit it or send it to the browser. Private repositories require explicit authorization.

No new model is required to *extract* architecture. Prefer deterministic parsers and manifests; an optional LLM may explain grounded evidence. The existing SZZ model is deployed but externally did not generalize to predicting CI failures.

- [ ] Add caching, job-level authentication, abuse protection and rate-limit-aware queues.
- [ ] Verify Windows/Linux tests, production smoke tests, performance and accessible UI.
- [ ] Publish npm patch only after CLI regression tests and executable version checks.
