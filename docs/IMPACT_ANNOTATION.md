# Evidence-backed impact annotation protocol

The automated collector gathers **unlabeled** case candidates from recently merged public GitHub PRs. A merged change is not proof that it was safe. A changed file is not proof that an unmodified dependent file was affected.

## Data collection
- Captured: source repo, PR number/link, merge date, base/head commit hashes, names and counts of changed files.
- Excluded: personal contributor details, PR body text, full diffs, unverified failure labels.
- Output: ignored JSONL under data/candidates, plus a manifest; GitHub Actions stores both as an artifact.

## Future gold-quality annotations
1. Check out the exact base and head commits in a sandbox.
2. Locate changed symbols using a language parser and capture file:line positions.
3. Trace imports and call sites, separately classifying static evidence and dynamic guesses.
4. Record affected symbol, evidence location, and whether failure was actually observed in tests.
5. Ask an independent second annotator to review; resolve disagreements before using labels for evaluation.

Suggested evidence categories:
- confirmed_structural_dependency
- possible_dynamic_dependency
- observed_test_failure
- unresolved

Keep risk labels (SZZ inferred bug introduction) separate from impact annotations (supported dependency paths / observed test failures). Never train on the unlabeled collection.
