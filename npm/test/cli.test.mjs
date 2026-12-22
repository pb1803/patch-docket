import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { parseArgs, parseGithubRepo, parseNumstat } from "../bin/patch-docket.mjs";

describe("npm CLI contract", () => {
  it("defaults to simple staged scan", () => {
    assert.deepEqual(parseArgs([]), { mode: "scan" });
    assert.deepEqual(parseArgs(["scan"]), { mode: "scan" });
    assert.deepEqual(parseArgs(["architecture"]), { mode: "architecture" });
    assert.equal(parseArgs(["--help"]).mode, "help");
  });
  it("rejects unsafe GitHub inputs", () => {
    assert.deepEqual(parseGithubRepo("https://github.com/psf/requests"),
                     { owner: "psf", repo: "requests" });
    for (const url of ["https://evil.example/foo/bar", "https://github.com/owner/repo?x=1",
                       "https://github.com/owner/repo/tree/main"]) {
      assert.throws(() => parseGithubRepo(url));
    }
  });
  it("parses Git metadata without executing code", () => {
    assert.deepEqual(parseNumstat("3\t1\tsrc/a.ts\n-\t-\tassets/logo.png\n"),
      [{ path: "src/a.ts", additions: 3, deletions: 1 },
       { path: "assets/logo.png", additions: null, deletions: null }]);
  });
});
