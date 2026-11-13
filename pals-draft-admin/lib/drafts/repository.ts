import "server-only";

import { assertDraftCatalogReady } from "@/lib/db/readiness";
import { withDraftDatabase } from "@/lib/db/pool";
import { DRAFT_PAGE_SIZE } from "@/lib/drafts/filters";
import { mapDraftDetail, mapDraftSummary } from "@/lib/drafts/mapper";
import {
  DRAFT_COUNT_SQL,
  DRAFT_DETAIL_SQL,
  DRAFT_LIST_SQL,
  escapeIlikeLiteral
} from "@/lib/drafts/queries";
import type {
  DraftDetail,
  DraftFilters,
  DraftListResult
} from "@/lib/drafts/types";

export async function listDrafts(filters: DraftFilters): Promise<DraftListResult> {
  return withDraftDatabase("list_drafts", async (client) => {
    await assertDraftCatalogReady(client);

    const values = queryValues(filters);
    const countResult = await client.query<{ total: number }>(DRAFT_COUNT_SQL, values);

    const total = countResult.rows[0]?.total ?? 0;
    const lastPage = Math.max(1, Math.ceil(total / DRAFT_PAGE_SIZE));
    const page = Math.min(filters.page, lastPage);
    const offset = (page - 1) * DRAFT_PAGE_SIZE;
    const draftsResult = await client.query<Record<string, unknown>>(DRAFT_LIST_SQL, [
      ...values,
      DRAFT_PAGE_SIZE,
      offset
    ]);
    return {
      drafts: draftsResult.rows.map(mapDraftSummary),
      filters: { ...filters, page },
      pageSize: DRAFT_PAGE_SIZE,
      total
    };
  });
}

export async function getDraft(draftId: string): Promise<DraftDetail | null> {
  return withDraftDatabase("get_draft", async (client) => {
    await assertDraftCatalogReady(client);
    const result = await client.query<Record<string, unknown>>(DRAFT_DETAIL_SQL, [draftId]);
    const row = result.rows[0];
    return row ? mapDraftDetail(row) : null;
  });
}

function queryValues(
  filters: DraftFilters
): [string | null, string | null] {
  const query = filters.query || null;
  return [
    query,
    query ? escapeIlikeLiteral(query) : null
  ];
}
