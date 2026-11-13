import { CircleCheck, Rows3 } from "lucide-react";

import { DraftFilters } from "@/components/DraftFilters";
import { DraftTable } from "@/components/DraftTable";
import { Pagination } from "@/components/Pagination";
import type { DraftListResult } from "@/lib/drafts/types";

interface DraftExplorerViewProps {
  result: DraftListResult;
}

export function DraftExplorerView({ result }: DraftExplorerViewProps) {
  return (
    <main className="pageShell">
      <div className="pageHeading">
        <div>
          <p className="eyebrow">DSP catalog</p>
          <h1>Drafts</h1>
        </div>
        <div className="headingMeta">
          <span>
            <Rows3 aria-hidden="true" size={15} />
            {result.total.toLocaleString()} records
          </span>
          <span>
            <CircleCheck aria-hidden="true" size={15} />
            Database online
          </span>
        </div>
      </div>
      <DraftFilters filters={result.filters} />
      <DraftTable drafts={result.drafts} filters={result.filters} />
      <Pagination filters={result.filters} pageSize={result.pageSize} total={result.total} />
    </main>
  );
}
