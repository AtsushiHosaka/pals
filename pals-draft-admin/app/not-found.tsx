import { FileQuestion } from "lucide-react";
import Link from "next/link";

export default function NotFound() {
  return (
    <main className="pageShell pageShellNarrow">
      <section
        className="statePanel"
        role="alert"
        aria-labelledby="not-found-title"
      >
        <FileQuestion aria-hidden="true" size={24} strokeWidth={1.5} />
        <p className="eyebrow">404</p>
        <h1 id="not-found-title">Draft not found</h1>
        <p>The requested draft is not present in the connected database.</p>
        <Link className="secondaryButton" href="/drafts">
          Return to drafts
        </Link>
      </section>
    </main>
  );
}
