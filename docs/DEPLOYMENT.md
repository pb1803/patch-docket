# Deployment and availability

## Current live architecture

| Component | Provider | URL / source | Lifetime |
|---|---|---|---|
| Public React app | Vercel static assets/CDN | https://patch-docket.vercel.app | Served on request; no Python process to keep alive |
| Public repo analysis | Vercel Functions | https://patch-docket.vercel.app/api/public/analyze | Serverless/on-demand |
| Research model | Vercel Functions, portable pre-validated JSON | https://patch-docket.vercel.app/api/model/score | Serverless/on-demand |
| Local full source analyzer | User's computer | Python CLI/FastAPI on loopback | Runs only while started locally |
| npm CLI | Node installed on user's computer | GitHub-source package | On demand |

The model endpoint serves a portable JSON histogram-gradient-boosting model and has no dependency on Render or a continually running Python server. The model was exported from a pinned, trusted training artifact and matched the original scikit-learn model in 256 numerical parity cases (max absolute difference zero).

### Availability verification

The deployed model reports its status with:

```bash
curl https://patch-docket.vercel.app/api/model/score
```

Successful response should include `"status": "deployed"`, provenance, and the numerical parity report. The public explorer is a POST-only API, not a general GET liveness endpoint.

GitHub Actions external smoke tests the hosted model and public repository analysis using real open-source repositories. See [external service run](https://github.com/pb1803/patch-docket/actions/runs/50996723224).

### Why no Render web service was created

**Render's free web services spin down after inactivity.** Deploying the research model on a free Render web service would introduce cold starts and would not guarantee that the application stays active. A paid instance can avoid idle spin-down but would incur costs and needs account/plan authorization.

For the current workload Vercel Functions are the correct fit: they start on request and need no manually maintained keep-alive process. They are not an uptime guarantee; quotas, service incidents, API rate limits and deployment failures still apply. Neither a cron ping nor automated traffic is needed to "keep Vercel active."

If future requirements introduce a heavy Python ML model, private background processing or long-running tasks, deploy those behind a secured API using an explicitly chosen paid Render plan and a user-selected Render workspace. The public app should not execute untrusted GitHub code in a persistent server.

## Operations checklist

- [x] Public Vercel production deployment
- [x] Portable model artifact checked for exact parity
- [x] Model GET status available
- [x] Public-repo GitHub API analysis, CI evidence and source-graph smoke tested externally
- [x] Windows/Linux CI and React production build
- [x] No unexpected Render sleep dependency
- [ ] npm registry publishing (requires owner's login/trusted publishing)
- [ ] Paid SLA/continuous uptime monitoring, if requested
- [ ] Independent human-adjudicated real-defect evaluation (scientific limitation)

See [Model card](MODEL_CARD.md), [External evaluation](EXTERNAL_CI_EVAL.md) and [README](../README.md).
