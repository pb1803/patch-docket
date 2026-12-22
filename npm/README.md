# Patch Docket CLI (npm package candidate)

Fast, read-only Git metadata overview. Zero third-party Node runtime dependencies.

```bash
npx patch-docket-cli
npx patch-docket-cli psf/requests
```

The first command summarizes **staged Git change statistics** in the current local repository. The second reads public GitHub repository information and recent commit messages. This npm package **does not** bundle the full Python AST/Tree-sitter analyzer, run tests, make failure predictions, or silently execute repository code.

For full source-level dependency paths, use the separately installed Python package and local dashboard from the main repository.

Publishing: run `npm test`, `npm pack --dry-run`, then authenticate to npm and publish from this directory. Configure npm two-factor authentication or trusted publishing first. Package-name availability and registry publication have not yet been confirmed.

## Install today without registry publishing

```bash
npm install -g github:pb1803/patch-docket
patch-docket scan
patch-docket psf/requests
```

For source-level analysis install the Python engine in the current virtual environment; `patch-docket scan` detects and uses it. The `patch-docket architecture` command emits a bounded full-source Git-index dependency diagram and requires Python. Only the `npm/` subdirectory is the candidate registry package; the root `package.json` is intentionally private and exists solely to make GitHub-source installation work.
