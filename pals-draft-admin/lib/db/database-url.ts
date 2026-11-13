const PSYCOPG_SCHEME = "postgresql+psycopg://";

export function normalizeDatabaseUrl(value: string): string {
  const trimmed = value.trim();
  const normalized = trimmed.startsWith(PSYCOPG_SCHEME)
    ? `postgresql://${trimmed.slice(PSYCOPG_SCHEME.length)}`
    : trimmed;

  let parsed: URL;
  try {
    parsed = new URL(normalized);
  } catch {
    throw new Error("PALS_DATABASE_URL must be a valid PostgreSQL URL.");
  }

  if (!['postgresql:', 'postgres:'].includes(parsed.protocol) || !parsed.hostname) {
    throw new Error("PALS_DATABASE_URL must use a PostgreSQL URL scheme and include a host.");
  }
  if (decodeURIComponent(parsed.username) !== "pals_draft_reader") {
    throw new Error("PALS_DATABASE_URL must authenticate as pals_draft_reader.");
  }
  const forbiddenParameters = new Set([
    "application_name",
    "database",
    "dbname",
    "host",
    "options",
    "password",
    "port",
    "role",
    "user"
  ]);
  for (const key of parsed.searchParams.keys()) {
    if (forbiddenParameters.has(key.toLowerCase())) {
      throw new Error(
        "PALS_DATABASE_URL must not override the reader identity or session options."
      );
    }
  }

  return normalized;
}
