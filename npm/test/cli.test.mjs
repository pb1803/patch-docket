import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { parseArgs, parseGithubRepo, parseNumstat, extractModelFeatures } from "../bin/patch-docket.mjs";

describe("npm CLI contract", () => {
  it("defaults to simple staged scan", () => {
    assert.deepEqual(parseArgs([]), { mode: "scan", ml: false });
    assert.deepEqual(parseArgs(["scan"]), { mode: "scan", ml: false });
    assert.deepEqual(parseArgs(["scan", "--ml"]), { mode: "scan", ml: true });
    assert.equal(parseArgs(["scan", "--unknown"]).mode, "invalid");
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
  it("extracts numeric-only model features from staged metadata", () => {
    const features = extractModelFeatures("@@ -1 +1 @@\n", [
      {path:"src/a.ts",additions:4,deletions:2},
      {path:"tests/a.test.ts",additions:3,deletions:0}
    ]);
    assert.deepEqual(features, {nfiles:2,la:7,ld:2,hunks:1,ndirs:2,nexts:1,test_ratio:0.5});
    assert.equal(Object.keys(features).length, 7);
  });
  it("parses Git metadata without executing code", () => {
    assert.deepEqual(parseNumstat("3\t1\tsrc/a.ts\n-\t-\tassets/logo.png\n"),
      [{ path: "src/a.ts", additions: 3, deletions: 1 },
       { path: "assets/logo.png", additions: null, deletions: null }]);
  });
});
