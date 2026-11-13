import type { PoolClient } from "pg";
import { describe, expect, it, vi } from "vitest";

vi.mock("server-only", () => ({}));

import {
  assertDraftCatalogReady,
  DEFAULT_DRAFT_CATALOG_SCHEMA_VERSION,
  DRAFT_CATALOG_VERSION_SQL
} from "@/lib/db/readiness";
import {
  DRAFT_SCHEMA_SQL,
  REQUIRED_DRAFT_COLUMNS,
  REQUIRED_DRAFT_COLUMN_TYPES
} from "@/lib/drafts/queries";

describe("Draft catalog readiness", () => {
  it("verifies the API-owned view and exact PFI schema token", async () => {
    const query = vi.fn(async (sql: string, values?: unknown[]) => {
      if (sql === DRAFT_SCHEMA_SQL) return schemaResult();
      if (sql === DRAFT_CATALOG_VERSION_SQL) {
        expect(values).toEqual([DEFAULT_DRAFT_CATALOG_SCHEMA_VERSION]);
        return { rows: [{ ready: true }] };
      }
      throw new Error("Unexpected SQL");
    });

    await expect(
      assertDraftCatalogReady({ query } as unknown as PoolClient)
    ).resolves.toEqual({
      database: true,
      schema: true
    });
  });

  it("fails readiness when the exact PFI schema token is absent", async () => {
    const query = vi.fn(async (sql: string, values?: unknown[]) => {
      if (sql === DRAFT_SCHEMA_SQL) return schemaResult();
      if (sql === DRAFT_CATALOG_VERSION_SQL) {
        expect(values).toEqual([DEFAULT_DRAFT_CATALOG_SCHEMA_VERSION]);
        return { rows: [{ ready: false }] };
      }
      throw new Error("Unexpected SQL");
    });

    await expect(
      assertDraftCatalogReady({ query } as unknown as PoolClient)
    ).rejects.toMatchObject({
      kind: "schema",
      message:
        "Draft catalog schema version pals.proof-flow-index-api-schema.v1 is not applied."
    });
  });

  it.each([
    {
      expected: "dsp_drafts: expected view relation kind v, found r",
      mutate: (rows: ReturnType<typeof schemaResult>["rows"]) => {
        for (const row of rows) row.relation_kind = "r";
      }
    }
  ])("rejects an invalid schema constraint: $expected", async ({ expected, mutate }) => {
    const schema = schemaResult();
    mutate(schema.rows);
    const query = vi.fn(async (sql: string) => {
      if (sql === DRAFT_SCHEMA_SQL) return schema;
      throw new Error("Version check must not run for an invalid schema");
    });

    await expect(
      assertDraftCatalogReady({ query } as unknown as PoolClient)
    ).rejects.toMatchObject({
      kind: "schema",
      invalidColumns: [expected]
    });
    expect(query).toHaveBeenCalledOnce();
  });
});

function schemaResult() {
  return {
    rows: REQUIRED_DRAFT_COLUMNS.map((column_name) => ({
      column_name,
      formatted_type:
        column_name === "embedding"
          ? "vector(768)"
          : REQUIRED_DRAFT_COLUMN_TYPES[column_name],
      relation_kind: "v"
    }))
  };
}
