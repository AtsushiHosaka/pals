import { readFileSync } from "node:fs";
import { resolve } from "node:path";

import { describe, expect, it, vi } from "vitest";

vi.mock("server-only", () => ({}));

import { GET } from "@/app/api/ready/route";
import { DatabaseErrorPanel } from "@/components/DatabaseErrorPanel";
import {
  DraftDatabaseError,
  toDatabaseIssue
} from "@/lib/db/errors";
import { logDraftDatabaseError } from "@/lib/db/logging";
import { normalizeDatabaseUrl } from "@/lib/db/database-url";
import {
  DRAFT_COUNT_SQL,
  DRAFT_DETAIL_SQL,
  DRAFT_LIST_SQL
} from "@/lib/drafts/queries";
import { render, screen } from "@testing-library/react";

describe("PFI Draft-admin closed boundary", () => {
  it("requires the exact pals_draft_reader database identity", () => {
    expect(() =>
      normalizeDatabaseUrl("postgresql://other:secret@localhost:5432/pals")
    ).toThrow(/pals_draft_reader/);
  });

  it("contains only read SQL over the five-column projection", () => {
    const sql = [DRAFT_LIST_SQL, DRAFT_COUNT_SQL, DRAFT_DETAIL_SQL].join("\n");
    expect(sql).not.toMatch(/\b(?:insert|update|delete|truncate|alter|create|drop)\b/i);
    expect(sql).not.toContain("embedding");
    expect(DRAFT_DETAIL_SQL).toContain("d.sketch_steps");
  });

  it("emits the exact six-field content-free log", () => {
    const consoleError = vi.spyOn(console, "error").mockImplementation(() => undefined);
    const issue = new DraftDatabaseError("schema", "leak: embedding SQLSTATE 42P01", {
      correlationId: "0a50a380-a22d-4478-b4b8-f13de0b67813"
    });

    logDraftDatabaseError("readiness", issue);

    expect(JSON.parse(String(consoleError.mock.calls[0]?.[0]))).toEqual({
      event: "draft_database_error",
      service: "pals-draft-admin",
      operation: "readiness",
      kind: "schema",
      correlation_id: "0a50a380-a22d-4478-b4b8-f13de0b67813"
    });
  });

  it.each([
    ["configuration", "Database configuration required", "Draft inspection is not configured."],
    ["connection", "Database unavailable", "Draft inspection is temporarily unavailable."],
    [
      "schema",
      "Draft schema is not ready",
      "Draft inspection is unavailable until the catalog contract is restored."
    ],
    ["query", "Database request failed", "The draft database could not be read."]
  ] as const)("projects %s to fixed UI copy", (kind, title, message) => {
    expect(
      toDatabaseIssue(
        new DraftDatabaseError(kind, "raw driver diagnostic", {
          correlationId: "0a50a380-a22d-4478-b4b8-f13de0b67813"
        })
      )
    ).toEqual({
      kind,
      correlation_id: "0a50a380-a22d-4478-b4b8-f13de0b67813",
      title,
      message
    });
  });

  it("replaces an invalid correlation ID with a lowercase UUIDv4", () => {
    const issue = toDatabaseIssue(
      new DraftDatabaseError("query", "raw driver diagnostic", {
        correlationId: "NOT-A-UUID"
      })
    );

    expect(issue.correlation_id).toMatch(
      /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/
    );
  });

  it("collapses an unknown or mutated kind to the fixed query projection", () => {
    const error = new DraftDatabaseError(
      "unknown" as never,
      "raw SQLSTATE 42501 diagnostic",
      { correlationId: "0a50a380-a22d-4478-b4b8-f13de0b67813" }
    );
    Object.assign(error, {
      embedding: [1, 2, 3],
      kind_duplicate: "schema"
    });

    expect(toDatabaseIssue(error)).toEqual({
      kind: "query",
      correlation_id: expect.stringMatching(
        /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/
      ),
      title: "Database request failed",
      message: "The draft database could not be read."
    });
  });

  it("renders only the fixed issue projection", () => {
    render(
      <DatabaseErrorPanel
        issue={{
          kind: "schema",
          correlation_id: "0a50a380-a22d-4478-b4b8-f13de0b67813",
          title: "Draft schema is not ready",
          message:
            "Draft inspection is unavailable until the catalog contract is restored."
        }}
        retryHref="/drafts"
      />
    );
    expect(screen.getByRole("alert")).toHaveTextContent(
      "Draft inspection is unavailable until the catalog contract is restored."
    );
    expect(screen.queryByText(/embedding|column|SQLSTATE/i)).not.toBeInTheDocument();
  });

  it("contains no role creation or privilege administration artifact", () => {
    const rolePath = resolve(process.cwd(), "db/init-readonly-role.sql");
    expect(() => readFileSync(rolePath, "utf8")).toThrow();
  });

  it("keeps readiness cache-free", async () => {
    const response = await GET();
    expect(response.headers.get("cache-control")).toBe("no-store");
  });
});
