import { describe, expect, it } from "vitest";

import { normalizeDatabaseUrl } from "@/lib/db/database-url";

describe("normalizeDatabaseUrl", () => {
  it("accepts standard PostgreSQL URLs", () => {
    expect(normalizeDatabaseUrl("postgresql://pals_draft_reader:secret@localhost:55432/pals")).toBe(
      "postgresql://pals_draft_reader:secret@localhost:55432/pals"
    );
  });

  it("normalizes the Python psycopg scheme", () => {
    expect(normalizeDatabaseUrl("postgresql+psycopg://pals_draft_reader:pals@postgres:5432/pals")).toBe(
      "postgresql://pals_draft_reader:pals@postgres:5432/pals"
    );
  });

  it("rejects non-PostgreSQL URLs", () => {
    expect(() => normalizeDatabaseUrl("https://db.example.test/pals")).toThrow(
      /PostgreSQL URL scheme/
    );
  });

  it("rejects every other database identity", () => {
    expect(() =>
      normalizeDatabaseUrl("postgresql://pals:secret@localhost:55432/pals")
    ).toThrow(/pals_draft_reader/);
  });

  it.each([
    "user=postgres",
    "options=-c%20default_transaction_read_only%3Doff",
    "OPTIONS=-c%20role%3Dpostgres",
    "application_name=override",
    "role=postgres"
  ])("rejects connection-string session override %s", (parameter) => {
    expect(() =>
      normalizeDatabaseUrl(
        `postgresql://pals_draft_reader:secret@localhost:55432/pals?${parameter}`
      )
    ).toThrow(/must not override/);
  });
});
