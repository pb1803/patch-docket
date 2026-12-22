import { test } from "node:test";
import assert from "node:assert/strict";
import { normalizeFeatures, portableScore } from "./scorer.mjs";
import model from "../../model/risk_v1.json" with { type: "json" };
test("features are derived exactly as the Python training contract", () => {
  const x = normalizeFeatures({nfiles:2,la:12,ld:6,hunks:3,ndirs:1,nexts:2,test_ratio:0.5});
  assert.equal(x.churn,18);
  assert.equal(x.add_ratio,12/18);
  assert.equal(x.churn_per_file,9);
});
test("reject invalid feature values", () => {
  assert.throws(() => normalizeFeatures({}));
  assert.throws(() => normalizeFeatures({nfiles:1,la:1,ld:0,hunks:1,ndirs:2,nexts:1,test_ratio:0}));
});
test("deploy the original trained model as a portable scorer with verified metadata", () => {
  assert.equal(model.numerical_parity.cases,256);
  assert.ok(model.numerical_parity.max_abs_error <= 1e-12);
  const answer = portableScore(model,{nfiles:2,la:13,ld:5,hunks:4,ndirs:1,nexts:1,test_ratio:0});
  assert.ok(answer.experimental_szz_rank_score >= 0 && answer.experimental_szz_rank_score <= 1);
  assert.match(answer.warning,/NOT probability/);
});
