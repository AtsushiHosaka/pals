import { beforeEach, describe, expect, it, vi } from "vitest";

const databaseMocks = vi.hoisted(() => ({
  query: vi.fn(),
  withDraftDatabase: vi.fn()
}));

vi.mock("server-only", () => ({}));
vi.mock("@/lib/db/pool", () => ({
  withDraftDatabase: databaseMocks.withDraftDatabase
}));

import { DraftDatabaseError } from "@/lib/db/errors";
import { DRAFT_CATALOG_VERSION_SQL } from "@/lib/db/readiness";
import {
  DRAFT_COUNT_SQL,
  DRAFT_DETAIL_SQL,
  DRAFT_LIST_SQL,
  DRAFT_SCHEMA_SQL,
  REQUIRED_DRAFT_COLUMNS,
  REQUIRED_DRAFT_COLUMN_TYPES
} from "@/lib/drafts/queries";
import { getDraft, listDrafts } from "@/lib/drafts/repository";

type QueryClient = { query: typeof databaseMocks.query };
type DatabaseCallback = (client: QueryClient) => Promise<unknown>;

describe("draft repository", () => {
  beforeEach(() => {
    databaseMocks.query.mockReset();
    databaseMocks.withDraftDatabase.mockReset();
    databaseMocks.withDraftDatabase.mockImplementation(
      (_operation: string, callback: DatabaseCallback) =>
        callback({ query: databaseMocks.query })
    );
  });

  it("clamps an out-of-range page and sends parameterized values", async () => {
    databaseMocks.query.mockImplementation((sql: string) => {
      if (sql === DRAFT_SCHEMA_SQL) return schemaResult();
      if (sql === DRAFT_CATALOG_VERSION_SQL) return markerResult();
      if (sql === DRAFT_COUNT_SQL) return { rows: [{ total: 26 }] };
      if (sql === DRAFT_LIST_SQL) {
        return {
          rows: [
            {
              id: "rank_nullity",
              canonical_statement: "Rank-nullity theorem"
            }
          ]
        };
      }
      throw new Error("Unexpected SQL");
    });

    const result = await listDrafts({
      page: 99,
      query: "rank"
    });

    expect(databaseMocks.withDraftDatabase).toHaveBeenCalledWith(
      "list_drafts",
      expect.any(Function)
    );
    expect(databaseMocks.query).toHaveBeenCalledWith(DRAFT_COUNT_SQL, [
      "rank",
      "rank"
    ]);
    expect(databaseMocks.query).toHaveBeenCalledWith(DRAFT_LIST_SQL, [
      "rank",
      "rank",
      25,
      25
    ]);
    expect(result.filters.page).toBe(2);
    expect(result.drafts[0]?.id).toBe("rank_nullity");
  });

  it("reports embedding when the minimal schema contract is incomplete", async () => {
    databaseMocks.query.mockResolvedValue(
      schemaResult(REQUIRED_DRAFT_COLUMNS.filter((column) => column !== "embedding"))
    );

    const error = await listDrafts({
      page: 1,
      query: ""
    }).catch((caught: unknown) => caught);

    expect(error).toBeInstanceOf(DraftDatabaseError);
    expect(error).toMatchObject({ kind: "schema", missingColumns: ["embedding"] });
  });

  it("rejects a required column with the wrong PostgreSQL type", async () => {
    databaseMocks.query.mockResolvedValue(
      schemaResult(REQUIRED_DRAFT_COLUMNS, { embedding: "text" })
    );

    const error = await listDrafts({
      page: 1,
      query: ""
    }).catch((caught: unknown) => caught);

    expect(error).toMatchObject({
      kind: "schema",
      invalidColumns: ["embedding: expected vector(n), found text"]
    });
  });

  it("rejects columns outside the exact minimal schema", async () => {
    databaseMocks.query.mockResolvedValue(
      schemaResult([...REQUIRED_DRAFT_COLUMNS, "legacy_column"])
    );

    const error = await listDrafts({ page: 1, query: "" }).catch(
      (caught: unknown) => caught
    );

    expect(error).toMatchObject({
      kind: "schema",
      invalidColumns: ["legacy_column: unexpected column"]
    });
  });

  it("returns null when the requested draft is absent", async () => {
    databaseMocks.query.mockImplementation((sql: string) => {
      if (sql === DRAFT_SCHEMA_SQL) return schemaResult();
      if (sql === DRAFT_CATALOG_VERSION_SQL) return markerResult();
      if (sql === DRAFT_DETAIL_SQL) return { rows: [] };
      throw new Error("Unexpected SQL");
    });

    await expect(getDraft("missing-draft")).resolves.toBeNull();
    expect(databaseMocks.withDraftDatabase).toHaveBeenCalledWith(
      "get_draft",
      expect.any(Function)
    );
    expect(databaseMocks.query).toHaveBeenCalledWith(DRAFT_DETAIL_SQL, [
      "missing-draft"
    ]);
  });

  it.each([
    ["listDrafts", () => listDrafts({ page: 1, query: "" })],
    ["getDraft", () => getDraft("continuous_square")]
  ])("rejects %s when the v5 catalog marker is missing", async (_name, read) => {
    databaseMocks.query.mockImplementation((sql: string) => {
      if (sql === DRAFT_SCHEMA_SQL) return schemaResult();
      if (sql === DRAFT_CATALOG_VERSION_SQL) return markerResult(false);
      throw new Error("Draft query must not run without the catalog marker");
    });

    await expect(read()).rejects.toMatchObject({
      kind: "schema",
      message:
        "Draft catalog schema version pals.proof-flow-index-api-schema.v1 is not applied."
    });
    expect(databaseMocks.query).toHaveBeenCalledTimes(2);
  });
});

function markerResult(ready = true) {
  return { rows: [{ ready }] };
}

function schemaResult(
  columns: readonly string[] = REQUIRED_DRAFT_COLUMNS,
  overrides: Readonly<Record<string, string>> = {}
) {
  return {
    rows: columns.map((column_name) => ({
      column_name,
      formatted_type:
        overrides[column_name] ??
        (column_name === "embedding"
          ? "vector(768)"
          : REQUIRED_DRAFT_COLUMN_TYPES[
              column_name as keyof typeof REQUIRED_DRAFT_COLUMN_TYPES
            ]),
      relation_kind: "v"
    }))
  };
}
