import { describe, expect, it } from "vitest";

import { mapDraftDetail } from "@/lib/drafts/mapper";

describe("mapDraftDetail", () => {
  it("maps the five display columns and JSON sketch steps", () => {
    const draft = mapDraftDetail({
      id: "continuous_power",
      canonical_statement: "Power functions are continuous.",
      openmath_xml: "<OMOBJ />",
      proof_strategy: "Use induction.",
      sketch_steps: '["base", "step"]'
    });

    expect(draft).toMatchObject({
      id: "continuous_power",
      canonicalStatement: "Power functions are continuous.",
      openMathXml: "<OMOBJ />",
      proofStrategy: "Use induction.",
      sketchSteps: ["base", "step"]
    });
  });

  it("uses empty values for absent scalar data without inventing content", () => {
    const draft = mapDraftDetail({});
    expect(draft.openMathXml).toBe("");
    expect(draft.proofStrategy).toBe("");
    expect(draft.sketchSteps).toEqual([]);
  });
});
