import type { PoolClient } from "pg";

import { DraftDatabaseError } from "@/lib/db/errors";
import {
  DRAFT_SCHEMA_SQL,
  isExpectedDraftColumnType,
  REQUIRED_DRAFT_COLUMNS,
  REQUIRED_DRAFT_COLUMN_TYPES
} from "@/lib/drafts/queries";

interface DraftSchemaRow {
  column_name: string;
  formatted_type: string;
  relation_kind: string;
}

export async function assertDraftSchema(client: PoolClient): Promise<void> {
  const result = await client.query<DraftSchemaRow>(DRAFT_SCHEMA_SQL);
  if (result.rows.length === 0) {
    throw new DraftDatabaseError(
      "schema",
      "The public.dsp_drafts view does not exist. Run the API catalog migration and retry."
    );
  }

  const available = new Map(
    result.rows.map((row) => [row.column_name, row])
  );
  const requiredColumns = new Set<string>(REQUIRED_DRAFT_COLUMNS);
  const missingColumns = REQUIRED_DRAFT_COLUMNS.filter(
    (column) => !available.has(column)
  );
  const invalidColumns = REQUIRED_DRAFT_COLUMNS.flatMap((column) => {
    const actual = available.get(column);
    const expected =
      column === "embedding" ? "vector(n)" : REQUIRED_DRAFT_COLUMN_TYPES[column];
    if (actual === undefined) return [];

    const issues: string[] = [];
    if (!isExpectedDraftColumnType(column, actual.formatted_type)) {
      issues.push(`${column}: expected ${expected}, found ${actual.formatted_type}`);
    }
    return issues;
  });
  const relationKinds = new Set(result.rows.map((row) => row.relation_kind));
  const invalidRelationKinds = [...relationKinds]
    .filter((relationKind) => relationKind !== "v")
    .map(
      (relationKind) =>
        `dsp_drafts: expected view relation kind v, found ${relationKind}`
    );
  const unexpectedColumns = [...available.keys()]
    .filter((column) => !requiredColumns.has(column))
    .map((column) => `${column}: unexpected column`);

  if (
    missingColumns.length > 0 ||
    invalidRelationKinds.length > 0 ||
    invalidColumns.length > 0 ||
    unexpectedColumns.length > 0
  ) {
    throw new DraftDatabaseError(
      "schema",
      "The dsp_drafts view is connected but its admin UI migration is incomplete.",
      {
        invalidColumns: [
          ...invalidRelationKinds,
          ...invalidColumns,
          ...unexpectedColumns
        ],
        missingColumns
      }
    );
  }
}
