import type { Metadata } from "next";
import { notFound } from "next/navigation";

import { DatabaseErrorPanel } from "@/components/DatabaseErrorPanel";
import { DraftDetailView } from "@/components/DraftDetailView";
import { toDatabaseIssue, type DatabaseIssue } from "@/lib/db/errors";
import { safeDraftReturnHref, type DraftSearchParams } from "@/lib/drafts/filters";
import { getDraft } from "@/lib/drafts/repository";
import type { DraftDetail } from "@/lib/drafts/types";

export const dynamic = "force-dynamic";

export const metadata: Metadata = {
  title: "Draft detail"
};

interface DraftDetailPageProps {
  params: Promise<{ draftId: string }>;
  searchParams: Promise<DraftSearchParams>;
}

export default async function DraftDetailPage({
  params,
  searchParams
}: DraftDetailPageProps) {
  const [{ draftId }, returnParams] = await Promise.all([params, searchParams]);
  const backHref = safeDraftReturnHref(returnParams.from);
  let draft: DraftDetail | null | undefined;
  let issue: DatabaseIssue | undefined;

  try {
    draft = await getDraft(draftId);
  } catch (error) {
    issue = toDatabaseIssue(error);
  }

  if (issue) {
    return (
      <main className="pageShell pageShellNarrow">
        <DatabaseErrorPanel issue={issue} retryHref={backHref} />
      </main>
    );
  }

  if (!draft) notFound();
  return <DraftDetailView backHref={backHref} draft={draft} />;
}
