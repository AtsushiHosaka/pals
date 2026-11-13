import type { DraftDetail, DraftListResult } from "@/lib/drafts/types";

export const continuousSquare: DraftDetail = {
  id: "continuous_square",
  canonicalStatement: "Prove that the square function is continuous.",
  openMathXml:
    '<OMOBJ><OMA><OMS cd="relation1" name="eq"/><OMV name="f"/><OMV name="x2"/></OMA></OMOBJ>',
  proofStrategy: "Express x² as x · x, then compose standard continuity lemmas.",
  sketchSteps: [
    "The identity function on the reals is continuous.",
    "The product of continuous functions is continuous."
  ]
};

export const rankNullity: DraftDetail = {
  ...continuousSquare,
  id: "rank_nullity",
  canonicalStatement: "Prove the rank-nullity theorem.",
  openMathXml: ""
};

export const draftListResult: DraftListResult = {
  drafts: [continuousSquare, rankNullity],
  filters: {
    query: "continuous",
    page: 1
  },
  pageSize: 25,
  total: 2
};
