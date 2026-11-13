import { describe, expect, it } from "vitest";

import {
  buildDraftListHref,
  parseDraftFilters,
  safeDraftReturnHref
} from "@/lib/drafts/filters";

describe("draft filters", () => {
  it("parses and sanitizes search parameters", () => {
    expect(
      parseDraftFilters({
        page: "3",
        q: "  rank\u0000nullity  "
      })
    ).toEqual({
      page: 3,
      query: "rank nullity"
    });
  });

  it("falls back to the first page for invalid values", () => {
    expect(parseDraftFilters({ page: "-2" }).page).toBe(1);
    expect(parseDraftFilters({ page: "anything" }).page).toBe(1);
  });

  it("builds a stable return URL", () => {
    expect(
      buildDraftListHref({ query: "x squared", page: 2 })
    ).toBe("/drafts?q=x+squared&page=2");
  });

  it("rejects return URLs outside the draft list", () => {
    expect(safeDraftReturnHref("https://example.test")).toBe("/drafts");
    expect(safeDraftReturnHref("/drafts?q=rank")).toBe("/drafts?q=rank");
  });
});
