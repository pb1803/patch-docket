import model from "../../model/risk_v1.json" with { type: "json" };
import { portableScore } from "./scorer.mjs";

export default async function handler(req, res) {
  res.setHeader("Cache-Control", "no-store");
  if (!["GET", "POST"].includes(req.method))
    return res.status(405).json({ detail: "GET or POST required" });
  if (!model?.numerical_parity || model.numerical_parity.max_abs_error > 1e-12 ||
      !model.provenance?.model_sha256)
    return res.status(503).json({ detail: "Model provenance/parity validation unavailable" });
  if (req.method === "GET") return res.status(200).json({
    status: "deployed", model_kind: model.model_kind, target: model.target,
    original_training_run: model.provenance.training_run,
    numerical_parity: model.numerical_parity,
    external_validation: "Repository-disjoint historical SZZ held-out testing; no independent observed runtime failure labels.",
    warning: model.warning,
  });
  try {
    return res.status(200).json(portableScore(model, req.body?.features));
  } catch (error) {
    return res.status(422).json({ detail: error.message || "Invalid model features" });
  }
}
