import { RotateCcw, Search } from "lucide-react";
import Link from "next/link";

import type { DraftFilters } from "@/lib/drafts/types";

interface DraftFiltersProps {
  filters: DraftFilters;
}

export function DraftFilters({ filters }: DraftFiltersProps) {
  const isFiltered = Boolean(filters.query);

  return (
    <form
      key={filters.query}
      className="filterBar"
      action="/drafts"
      method="get"
      role="search"
    >
      <label className="searchField">
        <span>Search</span>
        <span className="inputWithIcon">
          <Search aria-hidden="true" size={16} />
          <input
            defaultValue={filters.query}
            maxLength={200}
            name="q"
            placeholder="ID, canonical statement, or proof strategy"
            type="search"
          />
        </span>
      </label>
      <div className="filterActions">
        <button className="primaryButton" type="submit">
          <Search aria-hidden="true" size={16} />
          Apply
        </button>
        {isFiltered ? (
          <Link className="textButton" href="/drafts">
            <RotateCcw aria-hidden="true" size={15} />
            Reset
          </Link>
        ) : null}
      </div>
    </form>
  );
}
