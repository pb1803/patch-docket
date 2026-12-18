# Phase 5 — Multi-language analysis, reliability, and distribution

Patch Docket **v0.5.0** now connects three conservative syntax analyzers to one staged-Git report and a local React/FastAPI dashboard.

## Language capability matrix

| Language | Files | Syntax-level symbols | Local references | Missing-argument checks |
|---|---|---|---|---|
| Python | `.py` | Python AST functions/classes/methods | Imports, aliases, direct calls | Yes, conservative |
| JavaScript | `.js`, `.jsx`, `.mjs`, `.cjs` | Tree-sitter functions and selected declarations | Relative ESM imports and static calls | Yes, simple positional arguments |
| TypeScript | `.ts`, `.tsx` | Tree-sitter functions and selected declarations | Relative ESM imports and static calls | Yes, simple positional arguments |
| C++ | `.cpp`, `.cc`, `.cxx`, `.hpp`, `.h`, `.hh`, `.hxx` | Tree-sitter free functions and prototypes | Quoted local headers and unambiguous free-function calls | Yes, simple positional arguments |
| Java, Go, Rust, PHP, C#, others | Recognized file extensions | Not implemented | Git diff statistics only | No |

These are **static source references**, not evidence that code executes or fails at runtime. Neither TypeScript type checking nor C++ compilation is performed.

### Known unsupported cases

JS/TS: dynamic imports and calls, arbitrary CommonJS reexports, package import resolution, tsconfig path aliases, complex type overloads and dynamic receivers.

C++: macros, conditional compilation, templates, overloaded names, namespaces, member/virtual methods, ADL, functions with pointers and complete build/link resolution. The analyzer deliberately omits ambiguous targets rather than claiming certainty.

## Install on Windows

Use your existing project checkout:

```powershell
cd E:\resume\patch-docket\patch-docket
git pull origin main
.\.venv\Scripts\python.exe -m pip install -e ".[dev,web,languages]"
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe scripts/run_dashboard.py
```

Open http://127.0.0.1:5173. If node_modules are missing, install them once with `cd web; npm install; cd ..` before starting the dashboard.

The language extra installs the Tree-sitter Python bindings plus the JavaScript, TypeScript and C++ grammar wheels. None of the analyzed project source is executed.

## TypeScript demo you can reproduce

From the repository root:

```powershell
.\.venv\Scripts\python.exe scripts/phase5_ts_demo.py prepare
```

This creates a **new sibling Git repository**, stages a breaking TypeScript function-signature change and writes an analyzer report under the ignored artifacts directory. Enter `E:\resume\patch-docket\patch-docket-ts-demo` in the dashboard and scan.

Then run:

```powershell
.\.venv\Scripts\python.exe scripts/phase5_ts_demo.py fix
```

This stages the corrected TypeScript caller, verifies that the earlier argument warning disappears and writes the after report. The tool refuses to overwrite existing project folders. It does not run TypeScript code.

[Verified TypeScript broken-to-fixed CI demo](https://github.com/pb1803/patch-docket/actions/runs/50324473368).

### Independent C++ header-change demo

To stage a real breaking C++ header edit in a fresh sibling Git repository:

```powershell
.\.venv\Scripts\python.exe scripts/phase5_cpp_demo.py prepare
.\.venv\Scripts\python.exe scripts/phase5_cpp_demo.py fix
```

Open the sibling `E:\resume\patch-docket\patch-docket-cpp-demo` path in the local dashboard. The first analysis traces both source callers and suggested C++ tests, and the second shows the argument mismatch warnings disappearing. This is static syntax evidence: no compiler and no C++ runtime are invoked.

[Verified C++ before/after GitHub Actions run](https://github.com/pb1803/patch-docket/actions/runs/50326428107).

## Packaging and CI

[Distribution build and clean-install workflow](https://github.com/pb1803/patch-docket/actions/workflows/distribution.yml) builds the version 0.5.0 Python wheel, source archive and compiled Vite frontend assets. It installs the wheel into a fresh Python environment, smoke-checks an actual TypeScript AST parse and imports the API before uploading artifacts.

[Successful distribution run](https://github.com/pb1803/patch-docket/actions/runs/50325190930).

Cross-platform GitHub CI checks the Python analyzers and frontend. At the first complete C++ regression check, **135 Python tests passed on Linux and Windows**, alongside **6 frontend interaction tests** and the Vite production build. These are automated development tests, not empirical cross-project impact precision.

**No public GitHub Release has been published, and no Vercel-hosted scanner can directly access your local Git index.** The app is intentionally local-first and uses a loopback-only FastAPI service.

## Evidence and interview discussion

Patch Docket trained a separate experimental SZZ risk baseline on **360,463 commits across 48 repositories**, evaluating on held-out repositories. These are heuristic historical defect labels and not observed test failures. Its cross-file graph predictions need separately reviewed ground truth.

An independent prior Python evaluation statically replayed 39 historical bug fixes and compared suggested tests with published filenames; FastAPI was 3/16 with at least one match while Black was 22/23. Both are selective dataset-specific test-file coverage, not a general defect accuracy score. [Detailed source methodology](PHASE3_HISTORICAL_VALIDATION.md).

Suitable portfolio wording:

> Built Patch Docket, a local-first Git change-impact analyzer with Python AST and Tree-sitter JS/TS/C++ adapters, static dependency graphs, source-evidence paths, and an interactive React Flow dashboard.

> Added a FastAPI scanning service, read-only staged Git index processing, cross-platform CI, deterministic before-and-after regression demos, and clean-install release packaging.

> Evaluated a separate histogram gradient boosting risk model on a multi-repository historical SZZ dataset, documenting label limitations and keeping ML scores distinct from observed code impact.

## Outstanding acceptance gates

- Independently annotate representative JS/TS and C++ source references with positive and negative examples, then report precision/recall.
- Measure process RSS and incremental graph update behavior at monorepo scale; parsing unchanged Git blobs only avoids some duplicate AST work.
- Conduct a full external security review of local APIs and repository reading beyond the current Host/Origin checks, file caps and concurrency limits.
- Publish a public tagged Release after an explicit release review, and investigate private desktop distribution separately if it is useful.
