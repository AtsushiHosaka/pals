import { DatabaseZap, RefreshCw } from "lucide-react";
import Link from "next/link";

import type { DatabaseIssue } from "@/lib/db/errors";

interface DatabaseErrorPanelProps {
  issue: DatabaseIssue;
  retryHref: string;
}

export function DatabaseErrorPanel({ issue, retryHref }: DatabaseErrorPanelProps) {
  return (
    <section className="statePanel databaseError" role="alert" aria-labelledby="db-error-title">
      <DatabaseZap aria-hidden="true" size={26} strokeWidth={1.5} />
      <p className="eyebrow">{issue.kind} error</p>
      <h1 id="db-error-title">{issue.title}</h1>
      <p>{issue.message}</p>
      <p className="correlationReference">
        Reference <code>{issue.correlation_id}</code>
      </p>
      <Link className="secondaryButton" href={retryHref}>
        <RefreshCw aria-hidden="true" size={16} />
        Retry
      </Link>
    </section>
  );
}
