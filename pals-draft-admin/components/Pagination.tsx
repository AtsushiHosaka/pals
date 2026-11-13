import { ChevronLeft, ChevronRight } from "lucide-react";
import Link from "next/link";

import { draftPageHref } from "@/lib/drafts/filters";
import type { DraftFilters } from "@/lib/drafts/types";

interface PaginationProps {
  filters: DraftFilters;
  pageSize: number;
  total: number;
}

export function Pagination({ filters, pageSize, total }: PaginationProps) {
  const totalPages = Math.max(1, Math.ceil(total / pageSize));
  const firstRow = total === 0 ? 0 : (filters.page - 1) * pageSize + 1;
  const lastRow = Math.min(filters.page * pageSize, total);

  return (
    <nav className="pagination" aria-label="Draft pages">
      <span>
        {firstRow}-{lastRow} of {total}
      </span>
      <div>
        {filters.page > 1 ? (
          <Link className="pageButton" href={draftPageHref(filters, filters.page - 1)}>
            <ChevronLeft aria-hidden="true" size={16} />
            Previous
          </Link>
        ) : (
          <span className="pageButton disabled" aria-disabled="true">
            <ChevronLeft aria-hidden="true" size={16} />
            Previous
          </span>
        )}
        <span className="pageNumber">
          Page {filters.page} of {totalPages}
        </span>
        {filters.page < totalPages ? (
          <Link className="pageButton" href={draftPageHref(filters, filters.page + 1)}>
            Next
            <ChevronRight aria-hidden="true" size={16} />
          </Link>
        ) : (
          <span className="pageButton disabled" aria-disabled="true">
            Next
            <ChevronRight aria-hidden="true" size={16} />
          </span>
        )}
      </div>
    </nav>
  );
}
