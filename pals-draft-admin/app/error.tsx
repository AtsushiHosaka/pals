"use client";

import { RefreshCw, TriangleAlert } from "lucide-react";

export default function GlobalError({ reset }: { reset: () => void }) {
  return (
    <main className="pageShell pageShellNarrow">
      <section className="statePanel" role="alert" aria-labelledby="app-error-title">
        <TriangleAlert aria-hidden="true" size={24} strokeWidth={1.5} />
        <p className="eyebrow">Application error</p>
        <h1 id="app-error-title">This view could not be rendered</h1>
        <p>No substitute data has been loaded.</p>
        <button className="secondaryButton" onClick={reset} type="button">
          <RefreshCw aria-hidden="true" size={16} />
          Retry
        </button>
      </section>
    </main>
  );
}
