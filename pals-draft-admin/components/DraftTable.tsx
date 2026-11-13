import { ArrowUpRight } from "lucide-react";
import Link from "next/link";

import { buildDraftListHref } from "@/lib/drafts/filters";
import type { DraftFilters, DraftSummary } from "@/lib/drafts/types";

interface DraftTableProps {
  drafts: readonly DraftSummary[];
  filters: DraftFilters;
}

export function DraftTable({ drafts, filters }: DraftTableProps) {
  if (drafts.length === 0) {
    return (
      <section className="emptyResults" aria-live="polite">
        <h2>No drafts found</h2>
        <p>The connected database returned no rows for the current filters.</p>
      </section>
    );
  }

  const returnHref = buildDraftListHref(filters);
  return (
    <>
      <div
        className="tableFrame"
        role="region"
        aria-label="Draft results"
        tabIndex={0}
      >
        <table>
          <caption className="srOnly">Draft catalog</caption>
          <thead>
            <tr>
              <th scope="col">Draft</th>
              <th scope="col" className="openColumn" aria-label="Open draft" />
            </tr>
          </thead>
          <tbody>
            {drafts.map((draft) => {
              const href = {
                pathname: `/drafts/${encodeURIComponent(draft.id)}`,
                query: { from: returnHref }
              };
              return (
                <tr key={draft.id}>
                  <td className="draftIdentityCell">
                    <Link href={href} dir="auto">
                      {draft.canonicalStatement}
                    </Link>
                    <code>{draft.id}</code>
                  </td>
                  <td className="openColumn">
                    <Link
                      className="rowOpenLink"
                      href={href}
                      aria-label={`Open ${draft.id}`}
                    >
                      <ArrowUpRight aria-hidden="true" size={17} />
                    </Link>
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </>
  );
}
