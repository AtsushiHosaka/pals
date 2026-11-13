import type { DraftFilters } from "@/lib/drafts/types";

type SearchParamValue = string | string[] | undefined;
export type DraftSearchParams = Record<string, SearchParamValue>;

export const DRAFT_PAGE_SIZE = 25;

export function parseDraftFilters(params: DraftSearchParams): DraftFilters {
  return {
    query: cleanText(firstValue(params.q), 200),
    page: parsePage(firstValue(params.page))
  };
}

export function buildDraftListHref(filters: DraftFilters): string {
  const params = new URLSearchParams();
  if (filters.query) params.set("q", filters.query);
  if (filters.page > 1) params.set("page", String(filters.page));
  const query = params.toString();
  return query ? `/drafts?${query}` : "/drafts";
}

export function draftPageHref(filters: DraftFilters, page: number): string {
  return buildDraftListHref({ ...filters, page: Math.max(1, page) });
}

export function safeDraftReturnHref(value: SearchParamValue): string {
  const candidate = firstValue(value);
  if (candidate === "/drafts" || candidate.startsWith("/drafts?")) {
    return candidate;
  }
  return "/drafts";
}

function firstValue(value: SearchParamValue): string {
  return Array.isArray(value) ? (value[0] ?? "") : (value ?? "");
}

function cleanText(value: string, maxLength: number): string {
  return value.replace(/[\u0000-\u001f\u007f]/g, " ").trim().slice(0, maxLength);
}

function parsePage(value: string): number {
  if (!/^\d+$/.test(value)) return 1;
  const page = Number.parseInt(value, 10);
  return Number.isSafeInteger(page) && page > 0 ? Math.min(page, 100_000) : 1;
}
