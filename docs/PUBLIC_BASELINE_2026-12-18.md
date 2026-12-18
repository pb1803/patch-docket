# Public graph baseline — 2026-12-18

**Source:** GitHub Actions run [50228934044](https://github.com/pb1803/patch-docket/actions/runs/50228934044), Linux, Python 3.13, Patch Docket commit `1289d1551e56ceed1a75e4b6d8395ba5e31acee2`.

| Public repository | Pinned source SHA | Python files parsed | AST parse errors | Resolved static call edges | Total scan seconds |
|---|---|---:|---:|---:|---:|
| [Flask](https://github.com/pallets/flask) | `49943b5a94413a530761350f04e896f76e8d620e` | 83 | 0 | 728 | 0.4996 |
| [pytest](https://github.com/pytest-dev/pytest) | `d5cef25fd01bbd87a51b9840ff30b4bd646793b2` | 274 | 0 | 5,628 | 2.6475 |
| [FastAPI](https://github.com/fastapi/fastapi) | `be154114d8e42cb8700f6da5e674581ee45acca0` | 1,244 | 0 | 3,733 | 4.5977 |

The time includes reading Git objects and building the full source AST/reference graph, **not a full staged-change reverse-impact scan**. The three projects were clean, with no staged changes. Because these results come from one GitHub-hosted environment, times are not measurements of Windows performance.

For additional context, the engine resolved approximately 22.1%, 21.5%, and 20.4% as many call edges as there were syntactic call expressions in Flask, pytest, and FastAPI respectively. This ratio does **not** measure true dependency resolution recall, precision, bug detection, or impact prediction: many syntactic calls target external packages, built-ins, and dynamic code.

Next: collect manually adjudicated public source reference edges and true downstream-impact cases, compare automated edges with those labels, measure type-aware dispatch and real scan latency on fixed source SHAs. The regression fixture set is deliberately too small and selected by us to support any generalization claim.
