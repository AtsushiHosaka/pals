import "server-only";

import { Pool, type PoolClient } from "pg";

import { normalizeDatabaseUrl } from "@/lib/db/database-url";
import {
  attachCorrelationId,
  createCorrelationId,
  DraftDatabaseError
} from "@/lib/db/errors";
import {
  logDraftDatabaseError,
  type DraftDatabaseOperation
} from "@/lib/db/logging";

interface PoolCache {
  databaseUrl: string;
  pool: Pool;
}

const globalWithPool = globalThis as typeof globalThis & {
  __palsDraftAdminPool?: PoolCache;
};

export async function withDraftDatabase<T>(
  operationName: DraftDatabaseOperation,
  operation: (client: PoolClient) => Promise<T>,
  options: { correlationId?: string } = {}
): Promise<T> {
  let client: PoolClient | undefined;
  const correlationId = options.correlationId ?? createCorrelationId();

  try {
    const pool = getPool();
    client = await pool.connect();
    return await operation(client);
  } catch (error) {
    const classified =
      error instanceof DraftDatabaseError ? error : classifyPostgresError(error);
    const issue = attachCorrelationId(classified, correlationId);
    logDraftDatabaseError(operationName, issue);
    throw issue;
  } finally {
    client?.release();
  }
}

function getPool(): Pool {
  const configuredUrl = process.env.PALS_DATABASE_URL?.trim();
  if (!configuredUrl) {
    throw new DraftDatabaseError(
      "configuration",
      "PALS_DATABASE_URL is not configured on the server. No sample data is shown."
    );
  }

  let databaseUrl: string;
  try {
    databaseUrl = normalizeDatabaseUrl(configuredUrl);
  } catch {
    throw new DraftDatabaseError(
      "configuration",
      "PALS_DATABASE_URL is invalid. Configure a PostgreSQL connection URL on the server."
    );
  }

  const cached = globalWithPool.__palsDraftAdminPool;
  if (cached?.databaseUrl === databaseUrl) {
    return cached.pool;
  }

  if (cached) {
    void cached.pool.end();
  }

  const pool = new Pool({
    application_name: "pals-draft-admin",
    allowExitOnIdle: true,
    connectionString: databaseUrl,
    connectionTimeoutMillis: 5_000,
    idleTimeoutMillis: 10_000,
    max: 5,
    options: "-c default_transaction_read_only=on"
  });
  globalWithPool.__palsDraftAdminPool = { databaseUrl, pool };
  return pool;
}

function classifyPostgresError(error: unknown): DraftDatabaseError {
  const code = postgresErrorCode(error);

  if (code === "42P01" || code === "42703" || code === "42883") {
    return new DraftDatabaseError(
      "schema",
      "The dsp_drafts table does not match the required admin UI schema. Run the agent database migration and retry."
    );
  }

  if (
    code?.startsWith("08") ||
    code?.startsWith("28") ||
    isConnectionError(error)
  ) {
    return new DraftDatabaseError(
      "connection",
      "PostgreSQL could not be reached with the configured server credentials. No sample data is shown."
    );
  }

  return new DraftDatabaseError(
    "query",
    "PostgreSQL rejected the draft query. Check the server logs and database permissions."
  );
}

function postgresErrorCode(error: unknown): string | undefined {
  if (typeof error !== "object" || error === null || !("code" in error)) {
    return undefined;
  }
  return typeof error.code === "string" ? error.code : undefined;
}

function isConnectionError(error: unknown): boolean {
  const code = postgresErrorCode(error);
  return code === "ECONNREFUSED" || code === "ENOTFOUND" || code === "ETIMEDOUT";
}
