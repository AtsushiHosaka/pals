import "server-only";

import type { PoolClient } from "pg";

import { DraftDatabaseError } from "@/lib/db/errors";
import { withDraftDatabase } from "@/lib/db/pool";
import { assertDraftSchema } from "@/lib/drafts/schema";

export const DEFAULT_DRAFT_CATALOG_SCHEMA_VERSION =
  "pals.proof-flow-index-api-schema.v1";

export const DRAFT_CATALOG_VERSION_SQL = `
  SELECT public.pals_draft_catalog_has_schema_version($1) AS ready
`;

export interface DraftReadinessChecks {
  database: true;
  schema: true;
}

export async function assertDraftCatalogReady(
  client: PoolClient
): Promise<DraftReadinessChecks> {
  await assertDraftSchema(client);
  const expectedVersion = expectedDraftCatalogSchemaVersion();

  const versionResult = await client.query<{ ready: boolean }>(
    DRAFT_CATALOG_VERSION_SQL,
    [expectedVersion]
  );
  if (versionResult.rows[0]?.ready !== true) {
    throw new DraftDatabaseError(
      "schema",
      `Draft catalog schema version ${expectedVersion} is not applied.`
    );
  }

  return {
    database: true,
    schema: true
  };
}

export function expectedDraftCatalogSchemaVersion(): string {
  return DEFAULT_DRAFT_CATALOG_SCHEMA_VERSION;
}

export function checkDraftReadiness(
  correlationId: string
): Promise<DraftReadinessChecks> {
  return withDraftDatabase("readiness", assertDraftCatalogReady, { correlationId });
}
