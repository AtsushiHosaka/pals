import {
  toDatabaseIssue,
  type DraftDatabaseError
} from "@/lib/db/errors";

export type DraftDatabaseOperation = "get_draft" | "list_drafts" | "readiness";

export function logDraftDatabaseError(
  operation: DraftDatabaseOperation,
  issue: DraftDatabaseError
): void {
  const projected = toDatabaseIssue(issue);
  const record = {
    event: "draft_database_error",
    service: "pals-draft-admin",
    operation,
    kind: projected.kind,
    correlation_id: projected.correlation_id
  };

  console.error(JSON.stringify(record));
}
