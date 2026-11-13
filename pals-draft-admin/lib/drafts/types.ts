export interface DraftFilters {
  query: string;
  page: number;
}

export interface DraftSummary {
  id: string;
  canonicalStatement: string;
}

export interface DraftDetail extends DraftSummary {
  openMathXml: string;
  proofStrategy: string;
  sketchSteps: readonly string[];
}

export interface DraftListResult {
  drafts: readonly DraftSummary[];
  filters: DraftFilters;
  pageSize: number;
  total: number;
}
