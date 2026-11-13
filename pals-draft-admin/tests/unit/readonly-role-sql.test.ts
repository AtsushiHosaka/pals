import { existsSync, readFileSync } from "node:fs";
import { resolve } from "node:path";

import { describe, expect, it } from "vitest";

describe("PFI reader-role ownership", () => {
  it("contains no Draft-admin role or privilege administration artifact", () => {
    expect(existsSync(resolve(process.cwd(), "db/init-readonly-role.sql"))).toBe(false);

    const sources = [
      "lib/db/pool.ts",
      "lib/db/readiness.ts",
      "lib/drafts/queries.ts",
      "lib/drafts/repository.ts"
    ]
      .map((path) => readFileSync(resolve(process.cwd(), path), "utf8"))
      .join("\n");
    expect(sources).not.toMatch(
      /\b(?:CREATE|ALTER|DROP)\s+ROLE\b|\bGRANT\b|\bREVOKE\b/i
    );
  });

  it("uses the exact API-owned content-free readiness function", () => {
    const readiness = readFileSync(
      resolve(process.cwd(), "lib/db/readiness.ts"),
      "utf8"
    );
    expect(readiness).toContain(
      "public.pals_draft_catalog_has_schema_version($1)"
    );
  });
});
