import { beforeEach, describe, expect, it, vi } from "vitest";

const readinessMocks = vi.hoisted(() => ({
  checkDraftReadiness: vi.fn()
}));

vi.mock("@/lib/db/readiness", () => ({
  checkDraftReadiness: readinessMocks.checkDraftReadiness
}));

import { GET } from "@/app/api/ready/route";
import { DraftDatabaseError } from "@/lib/db/errors";

describe("GET /api/ready", () => {
  beforeEach(() => {
    readinessMocks.checkDraftReadiness.mockReset();
  });

  it("returns readiness checks without caching", async () => {
    readinessMocks.checkDraftReadiness.mockResolvedValue({
      database: true,
      schema: true
    });

    const response = await GET();

    expect(response.status).toBe(200);
    expect(response.headers.get("cache-control")).toBe("no-store");
    expect(response.headers.get("x-correlation-id")).toBeNull();
    await expect(response.json()).resolves.toEqual({
      status: "ready",
      checks: { database: true, schema: true }
    });
  });

  it("returns 503 and the sanitized correlation ID on schema failure", async () => {
    readinessMocks.checkDraftReadiness.mockRejectedValue(
      new DraftDatabaseError("schema", "The required catalog version is absent.", {
        correlationId: "0a50a380-a22d-4478-b4b8-f13de0b67813"
      })
    );

    const response = await GET();

    expect(response.status).toBe(503);
    expect(response.headers.get("x-correlation-id")).toBeNull();
    await expect(response.json()).resolves.toEqual({
      status: "not_ready",
      error: {
        kind: "schema",
        correlation_id: "0a50a380-a22d-4478-b4b8-f13de0b67813"
      }
    });
  });
});
