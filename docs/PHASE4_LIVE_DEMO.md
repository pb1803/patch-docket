# One-click Phase 4 live acceptance demo

You no longer need to create or edit sample files yourself. The backend
creates a **separate** temporary Git repository with a known-good baseline
and stages a deliberately breaking function-contract change.

## From the dashboard (no Git commands)

1. Pull the latest code and refresh http://127.0.0.1:5173. If the server is
   not running, start it using your existing dashboard launcher.
2. Click **Generate real test project** in the highlighted panel.
3. The local API creates a new independent Git repository in your operating
   system's temporary folder, commits a working baseline, then stages only
   auth.py with a new required password parameter.
4. The dashboard automatically loads the **real Git scan**. Inspect:
   - Staged files: 1 (`auth.py`).
   - Changed Python function: `auth.py::verify_user`.
   - Affected files include `service.py` and `tests/test_service.py`.
   - Potential call mismatch: `service.py::login` calls the revised
     function without a required password argument.
   - Test recommendation: `tests/test_service.py`.
   - Real graph edges between these functions and the test.
5. Click **Apply fix & rescan**. The API changes only the generated
   `service.py` caller and stages it. The dashboard receives a new real
   analysis with two staged files and **zero possible argument mismatches**.
6. Explore the dependency graph and export the before/after report JSON.

The app does **not** run any repository source or tests through the API.
Therefore the dashboard reports source-level evidence, not verified runtime
failure.

## Optional single-command CLI / verified pytest results

From the Patch Docket repository root, with the virtual environment active:

```powershell
.\.venv\Scripts\python.exe scripts/phase4_demo.py prepare
.\.venv\Scripts\python.exe scripts/phase4_demo.py fix
```

The CLI runs *only this controlled, self-authored test file*: it confirms
a real Python TypeError in the broken scenario, and passes after the repair.
It writes the scan reports to the ignored local `artifacts/` folder.

**Safety:** the CLI default destination is the sibling
`../patch-docket-demo` directory. It refuses to overwrite an existing
folder. If that folder already exists, use the dashboard's **New demo**
button or specify a fresh `--destination` path. The tool will not
delete or reset existing user code.

## Continuous integration

[Phase 4 acceptance runs](https://github.com/pb1803/patch-docket/actions/workflows/phase4-demo.yml)
generate and upload **real broken and fixed JSON reports**. Unlike the original
synthetic UI preview, these artifacts come from an actual staged Git index.

This is a deterministic example designed to demonstrate one kind of
compatibility mismatch; it is not a claim of general real-world defect
prediction accuracy or support for non-Python symbol analysis.
