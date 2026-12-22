# Security policy

## Supported surface

Patch Docket's hosted public explorer accepts **public github.com repository-root URLs only**, translates them into GitHub API requests, applies bounded responses and does not clone or execute the inspected projects.

The Python engine uses local Git index and HEAD blobs. It does not run arbitrary source under analysis. Some *controlled demonstrations* may execute their own synthesized test fixture, never project code from a pasted GitHub URL.

The model-serving route loads a pinned, provenance-checked **portable JSON ensemble**, not an untrusted pickle. Do not call joblib.load on arbitrary uploads or external models.

## Reporting a vulnerability

Please use the repository's GitHub private vulnerability reporting feature if enabled. Otherwise, open a minimal non-exploitative issue describing the affected code path without public secrets, credentials or an actionable attack payload. Do not attach confidential source repositories.

## Deployment posture

- Public app and model API run on Vercel Functions.
- The advanced Python/FastAPI service defaults to local loopback access and is **not** exposed as a public remote-code analyzer.
- External services remain subject to API quotas, repository metadata availability, and provider access restrictions.
- No persistent Render web service is necessary for the present serverless model.

This document is not a claim of a professional penetration test or formal certification.
