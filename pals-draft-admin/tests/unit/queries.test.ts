import { describe, expect, it } from "vitest";

import {
  DRAFT_COUNT_SQL,
  DRAFT_DETAIL_SQL,
  DRAFT_LIST_SQL,
  DRAFT_SCHEMA_SQL,
  REQUIRED_DRAFT_COLUMNS,
  escapeIlikeLiteral
} from "@/lib/drafts/queries";

describe("draft SQL contract", () => {
  it("requires exactly the six minimal persisted columns", () => {
    expect(REQUIRED_DRAFT_COLUMNS).toEqual([
      "id",
      "canonical_statement",
      "openmath_xml",
      "proof_strategy",
      "sketch_steps",
      "embedding"
    ]);
    expect(DRAFT_DETAIL_SQL).toContain("d.openmath_xml");
    expect(DRAFT_DETAIL_SQL).not.toContain("d.embedding");
  });

  it("inspects the API-owned view kind and column types", () => {
    expect(DRAFT_SCHEMA_SQL).toContain("table_class.relkind AS relation_kind");
    expect(DRAFT_SCHEMA_SQL).not.toContain("attribute.attnotnull");
    expect(DRAFT_SCHEMA_SQL).not.toContain("pg_catalog.pg_index");
    expect(DRAFT_SCHEMA_SQL).not.toContain("pg_catalog.pg_attrdef");
  });

  it("searches ID, canonical statement, and proof strategy directly", () => {
    for (const sql of [DRAFT_LIST_SQL, DRAFT_COUNT_SQL]) {
      expect(sql).toContain("d.id ILIKE '%' || $2::text || '%' ESCAPE E'\\\\'");
      expect(sql).toContain(
        "d.canonical_statement ILIKE '%' || $2::text || '%' ESCAPE E'\\\\'"
      );
      expect(sql).toContain(
        "d.proof_strategy ILIKE '%' || $2::text || '%' ESCAPE E'\\\\'"
      );
      expect(sql).not.toContain("d.openmath_xml ILIKE");
    }
  });

  it("keeps user values parameterized", () => {
    for (const sql of [DRAFT_LIST_SQL, DRAFT_COUNT_SQL]) {
      expect(sql).toContain("$1::text");
      expect(sql).toContain("$2::text");
    }
    expect(DRAFT_LIST_SQL).toContain("LIMIT $3 OFFSET $4");
  });

  it("escapes ILIKE wildcard and escape characters as literals", () => {
    expect(escapeIlikeLiteral("100%_ready\\draft")).toBe(
      "100\\%\\_ready\\\\draft"
    );
  });
});
