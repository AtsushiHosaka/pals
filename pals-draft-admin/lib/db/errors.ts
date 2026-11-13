export type DraftDatabaseErrorKind =
  | "configuration"
  | "connection"
  | "schema"
  | "query";

interface DraftDatabaseErrorOptions {
  correlationId?: string;
  invalidColumns?: readonly string[];
  missingColumns?: readonly string[];
}

export class DraftDatabaseError extends Error {
  readonly kind: DraftDatabaseErrorKind;
  readonly missingColumns: readonly string[];
  readonly invalidColumns: readonly string[];
  readonly correlationId?: string;

  constructor(
    kind: DraftDatabaseErrorKind,
    message: string,
    options: DraftDatabaseErrorOptions = {}
  ) {
    super(message);
    this.name = "DraftDatabaseError";
    this.kind = kind;
    this.missingColumns = options.missingColumns ?? [];
    this.invalidColumns = options.invalidColumns ?? [];
    this.correlationId = options.correlationId;
  }
}

export interface DatabaseIssue {
  correlation_id: string;
  kind: DraftDatabaseErrorKind;
  title: string;
  message: string;
}

const UUID_V4_RE =
  /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/;
const DRAFT_DATABASE_ERROR_KINDS = new Set<DraftDatabaseErrorKind>([
  "configuration",
  "connection",
  "schema",
  "query"
]);

export function createCorrelationId(): string {
  return globalThis.crypto.randomUUID();
}

export function attachCorrelationId(
  error: DraftDatabaseError,
  correlationId: string
): DraftDatabaseError {
  if (error.correlationId && UUID_V4_RE.test(error.correlationId)) return error;

  const correlated = new DraftDatabaseError(error.kind, error.message, {
    correlationId: UUID_V4_RE.test(correlationId)
      ? correlationId
      : createCorrelationId(),
    invalidColumns: error.invalidColumns,
    missingColumns: error.missingColumns
  });
  correlated.stack = error.stack;
  return correlated;
}

export function toDatabaseIssue(error: unknown): DatabaseIssue {
  if (
    error instanceof DraftDatabaseError &&
    DRAFT_DATABASE_ERROR_KINDS.has(error.kind)
  ) {
    return {
      correlation_id:
        error.correlationId && UUID_V4_RE.test(error.correlationId)
          ? error.correlationId
          : createCorrelationId(),
      kind: error.kind,
      title: issueTitle(error.kind),
      message: issueMessage(error.kind)
    };
  }

  return {
    correlation_id: createCorrelationId(),
    kind: "query",
    title: "Database request failed",
    message: "The draft database could not be read."
  };
}

function issueMessage(kind: DraftDatabaseErrorKind): string {
  switch (kind) {
    case "configuration":
      return "Draft inspection is not configured.";
    case "connection":
      return "Draft inspection is temporarily unavailable.";
    case "schema":
      return "Draft inspection is unavailable until the catalog contract is restored.";
    case "query":
      return "The draft database could not be read.";
  }
}

function issueTitle(kind: DraftDatabaseErrorKind): string {
  switch (kind) {
    case "configuration":
      return "Database configuration required";
    case "connection":
      return "Database unavailable";
    case "schema":
      return "Draft schema is not ready";
    case "query":
      return "Database request failed";
  }
}
