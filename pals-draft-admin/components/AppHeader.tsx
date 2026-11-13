import { Database } from "lucide-react";
import Link from "next/link";

export function AppHeader() {
  return (
    <header className="appHeader">
      <div className="appHeaderInner">
        <Link className="brand" href="/drafts" aria-label="PALS Draft Registry">
          <span className="brandMark" aria-hidden="true">
            <Database size={18} strokeWidth={1.7} />
          </span>
          <span className="brandText">
            <strong>PALS</strong>
            <span>Draft Registry</span>
          </span>
        </Link>
        <span className="readOnlyLabel">Read only</span>
      </div>
    </header>
  );
}
