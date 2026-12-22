import { test, expect } from "vitest";
import { normalizeFeatures, portableScore } from "./scorer.mjs";
import model from "../../model/risk_v1.json" with { type: "json" };
test("features are derived exactly as the Python training contract", () => {
  const x = normalizeFeatures({nfiles:2,la:12,ld:6,hunks:3,ndirs:1,nexts:2,test_ratio:0.5});
  expect(x.churn).toBe(18);
  expect(x.add_ratio).toBe(12/18);
  expect(x.churn_per_file).toBe(9);
});
test("reject invalid feature values", () => {
  expect(() => normalizeFeatures({})).toThrow();
  expect(() => normalizeFeatures({nfiles:1,la:1,ld:0,hunks:1,ndirs:2,nexts:1,test_ratio:0})).toThrow();
});
test("deploy the original trained model as a portable scorer with verified metadata", () => {
  expect(model.numerical_parity.cases).toBe(256);
  expect(model.numerical_parity.max_abs_error).toBeLessThanOrEqual(1e-12);
  const answer = portableScore(model,{nfiles:2,la:13,ld:5,hunks:4,ndirs:1,nexts:1,test_ratio:0});
  expect(answer.experimental_szz_rank_score).toBeGreaterThanOrEqual(0);
  expect(answer.experimental_szz_rank_score).toBeLessThanOrEqual(1);
  expect(answer.warning).toMatch(/NOT probability/);
});
