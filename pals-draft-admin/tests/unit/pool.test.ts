import type { PoolConfig } from "pg";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const pgMocks = vi.hoisted(() => ({
  configs: [] as PoolConfig[],
  connect: vi.fn(),
  end: vi.fn(),
  release: vi.fn()
}));

vi.mock("server-only", () => ({}));
vi.mock("pg", () => ({
  Pool: class {
    constructor(config: PoolConfig) {
      pgMocks.configs.push(config);
    }

    connect() {
      return pgMocks.connect();
    }

    end() {
      return pgMocks.end();
    }
  }
}));

import { withDraftDatabase } from "@/lib/db/pool";

const originalDatabaseUrl = process.env.PALS_DATABASE_URL;

describe("draft database pool", () => {
  beforeEach(() => {
    delete (
      globalThis as typeof globalThis & { __palsDraftAdminPool?: unknown }
    ).__palsDraftAdminPool;
    pgMocks.configs.length = 0;
    pgMocks.connect.mockReset();
    pgMocks.end.mockReset();
    pgMocks.release.mockReset();
    pgMocks.end.mockResolvedValue(undefined);
  });

  afterEach(() => {
    if (originalDatabaseUrl === undefined) {
      delete process.env.PALS_DATABASE_URL;
    } else {
      process.env.PALS_DATABASE_URL = originalDatabaseUrl;
    }
  });

  it("forces every PostgreSQL session into read-only transaction mode", async () => {
    process.env.PALS_DATABASE_URL =
      "postgresql://pals_draft_reader:local@localhost:55432/pals";
    pgMocks.connect.mockResolvedValue({ release: pgMocks.release });

    await expect(withDraftDatabase("list_drafts", async () => "ok")).resolves.toBe("ok");

    expect(pgMocks.configs).toHaveLength(1);
    expect(pgMocks.configs[0]).toMatchObject({
      application_name: "pals-draft-admin",
      options: "-c default_transaction_read_only=on"
    });
    expect(pgMocks.release).toHaveBeenCalledOnce();
  });

  it("logs a structured connection error without the URL or credentials", async () => {
    const secret = "do-not-log-this-password";
    process.env.PALS_DATABASE_URL =
      `postgresql://pals_draft_reader:${secret}@localhost:55432/pals`;
    pgMocks.connect.mockRejectedValue(
      Object.assign(new Error(`Could not connect using ${process.env.PALS_DATABASE_URL}`), {
        code: "ECONNREFUSED"
      })
    );
    const consoleError = vi.spyOn(console, "error").mockImplementation(() => undefined);

    const caught = await withDraftDatabase("get_draft", async () => null).catch(
      (error: unknown) => error
    );

    expect(caught).toMatchObject({ kind: "connection" });

    expect(consoleError).toHaveBeenCalledOnce();
    const line = consoleError.mock.calls[0]?.[0];
    expect(typeof line).toBe("string");
    const record = JSON.parse(line as string);
    expect(record).toMatchObject({
      event: "draft_database_error",
      service: "pals-draft-admin",
      operation: "get_draft",
      kind: "connection"
    });
    expect(Object.keys(record).sort()).toEqual(
      ["correlation_id", "event", "kind", "operation", "service"].sort()
    );
    expect(record.correlation_id).toMatch(
      /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/
    );
    expect(caught).toMatchObject({ correlationId: record.correlation_id });
    expect(line).not.toContain(secret);
    expect(line).not.toContain("postgresql://");
  });

  it("maps a denied read to the content-free query member", async () => {
    process.env.PALS_DATABASE_URL =
      "postgresql://pals_draft_reader:local@localhost:55432/pals";
    pgMocks.connect.mockRejectedValue(
      Object.assign(new Error("permission denied for pfi_catalog_generations"), {
        code: "42501"
      })
    );
    const consoleError = vi.spyOn(console, "error").mockImplementation(() => undefined);

    const caught = await withDraftDatabase("list_drafts", async () => null).catch(
      (error: unknown) => error
    );

    expect(caught).toMatchObject({ kind: "query" });
    expect(JSON.parse(String(consoleError.mock.calls[0]?.[0]))).toMatchObject({
      event: "draft_database_error",
      operation: "list_drafts",
      kind: "query"
    });
    expect(String(consoleError.mock.calls[0]?.[0])).not.toContain(
      "pfi_catalog_generations"
    );
  });
});
