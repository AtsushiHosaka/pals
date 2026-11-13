import type { DraftDetail, DraftSummary } from "@/lib/drafts/types";

type DatabaseRow = Record<string, unknown>;

export function mapDraftSummary(row: DatabaseRow): DraftSummary {
  return {
    id: text(row.id),
    canonicalStatement: text(row.canonical_statement)
  };
}

export function mapDraftDetail(row: DatabaseRow): DraftDetail {
  return {
    ...mapDraftSummary(row),
    openMathXml: text(row.openmath_xml),
    proofStrategy: text(row.proof_strategy),
    sketchSteps: stringArray(row.sketch_steps)
  };
}

function text(value: unknown): string {
  return typeof value === "string" ? value : "";
}

function stringArray(value: unknown): readonly string[] {
  let candidate = value;
  if (typeof candidate === "string") {
    try {
      candidate = JSON.parse(candidate) as unknown;
    } catch {
      return [];
    }
  }

  return Array.isArray(candidate)
    ? candidate.filter((item): item is string => typeof item === "string")
    : [];
}
