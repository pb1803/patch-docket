/** Portable HistGradientBoosting inference, no pickle deserialization. */
export const BASE = ["nfiles","la","ld","hunks","ndirs","nexts","test_ratio"];
export function normalizeFeatures(base) {
  if (!base || typeof base !== "object" || Array.isArray(base)) throw Error("Supply seven Git feature values");
  const row = {};
  for (const key of BASE) {
    if (typeof base[key] !== "number" || !Number.isFinite(base[key]) ||
        base[key] < 0 || base[key] > 1e8) throw Error("Invalid Git feature " + key);
    row[key] = base[key];
  }
  if (row.test_ratio > 1 || row.nfiles > 3000 || row.ndirs > row.nfiles ||
      row.nexts > row.nfiles) throw Error("Feature combination is inconsistent");
  const churn = row.la + row.ld;
  return { ...row, churn, add_ratio: churn ? row.la / churn : 0,
    churn_per_file: churn / Math.max(row.nfiles, 1) };
}
export function portableScore(model, base) {
  if (model.schema_version !== "1.0" ||
      model.model_kind !== "histogram_gradient_boosting_binary" ||
      model.features?.length !== 10) throw Error("Unexpected model schema");
  const input = normalizeFeatures(base);
  const values = model.features.map(feature => input[feature]);
  let raw = model.baseline;
  for (const tree of model.trees) {
    let node = 0, done = false;
    for (let depth = 0; depth < 100; depth++) {
      const [feature, threshold, left, right, missingLeft, value, leaf] = tree[node];
      if (leaf) { raw += value; done = true; break; }
      const x = values[feature] ?? model.impute_medians[feature];
      node = (!Number.isFinite(x) && missingLeft) || x <= threshold ? left : right;
    }
    if (!done) throw Error("Invalid tree depth");
  }
  const score = 1 / (1 + Math.exp(-raw));
  return {
    experimental_szz_rank_score: Number(score.toFixed(6)),
    review_band: score >= model.threshold_from_validation ? "elevated" : "not_elevated",
    threshold_from_validation: model.threshold_from_validation,
    features: input, provenance: model.provenance,
    numerical_parity: model.numerical_parity,
    warning: "SZZ weak-label ranking; NOT probability of real failure or release readiness.",
  };
}
