import { readFileSync, readdirSync } from "node:fs";
import { resolve } from "node:path";

import { describe, expect, it } from "vitest";

describe("PFI Draft-admin source closure", () => {
  it("contains no candidate route, Agent/provider import, fallback, or write capability", () => {
    const productionFiles = ["app", "components", "lib"].flatMap(sourceFiles);
    const source = productionFiles
      .map((path) => readFileSync(resolve(process.cwd(), path), "utf8"))
      .join("\n");

    expect(source).not.toMatch(/proof-flow-index\/candidates/i);
    expect(source).not.toMatch(/pals[_-]agent|openai|rerank|embedding provider/i);
    expect(source).not.toMatch(/fixture fallback|packaged seed/i);
    const querySource = readFileSync(
      resolve(process.cwd(), "lib/drafts/queries.ts"),
      "utf8"
    );
    expect(querySource).not.toMatch(
      /\b(?:insert|update|delete|truncate|create table|alter table|drop table|grant|revoke)\b/i
    );
    expect(
      productionFiles.filter((path) => path.endsWith("/route.ts"))
    ).toEqual(["app/api/ready/route.ts"]);
  });

  it("declares no Agent, model-provider, or migration dependency", () => {
    const packageJson = JSON.parse(
      readFileSync(resolve(process.cwd(), "package.json"), "utf8")
    ) as { dependencies?: Record<string, string> };
    const names = Object.keys(packageJson.dependencies ?? {});

    expect(names).not.toContain("openai");
    expect(names).not.toContain("@langchain/openai");
    expect(names).not.toContain("pals-agent");
    expect(names).not.toContain("drizzle-orm");
    expect(names).not.toContain("prisma");
  });
});

function sourceFiles(relativeRoot: string): string[] {
  const absoluteRoot = resolve(process.cwd(), relativeRoot);
  return readdirSync(absoluteRoot, { withFileTypes: true }).flatMap((entry) => {
    const relativePath = `${relativeRoot}/${entry.name}`;
    if (entry.isDirectory()) return sourceFiles(relativePath);
    return /\.(?:ts|tsx)$/.test(entry.name) ? [relativePath] : [];
  });
}
