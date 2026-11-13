import type { Metadata } from "next";

import { DatabaseErrorPanel } from "@/components/DatabaseErrorPanel";
import { DraftExplorerView } from "@/components/DraftExplorerView";
import { toDatabaseIssue, type DatabaseIssue } from "@/lib/db/errors";
import { parseDraftFilters, type DraftSearchParams } from "@/lib/drafts/filters";
import { listDrafts } from "@/lib/drafts/repository";
import type { DraftListResult } from "@/lib/drafts/types";

export const dynamic = "force-dynamic";

export const metadata: Metadata = {
  title: "Drafts"
};

interface DraftsPageProps {
  searchParams: Promise<DraftSearchParams>;
}

export default async function DraftsPage({ searchParams }: DraftsPageProps) {
  const filters = parseDraftFilters(await searchParams);
  let result: DraftListResult | undefined;
  let issue: DatabaseIssue | undefined;

  try {
    result = await listDrafts(filters);
  } catch (error) {
    issue = toDatabaseIssue(error);
  }

  if (issue) {
    return (
      <main className="pageShell pageShellNarrow">
        <DatabaseErrorPanel issue={issue} retryHref="/drafts" />
      </main>
    );
  }

  return <DraftExplorerView result={result!} />;
}
