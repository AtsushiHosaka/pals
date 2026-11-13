import { beforeEach, describe, expect, it, vi } from "vitest";

const routeMocks = vi.hoisted(() => ({
  getDraft: vi.fn(),
  notFound: vi.fn()
}));

vi.mock("@/lib/drafts/repository", () => ({
  getDraft: routeMocks.getDraft
}));
vi.mock("next/navigation", () => ({
  notFound: routeMocks.notFound
}));

import DraftDetailPage from "@/app/drafts/[draftId]/page";

describe("DraftDetailPage", () => {
  beforeEach(() => {
    routeMocks.getDraft.mockReset();
    routeMocks.notFound.mockReset();
    routeMocks.notFound.mockImplementation(() => {
      throw new Error("NEXT_HTTP_ERROR_FALLBACK;404");
    });
  });

  it("delegates an absent repository record to the Next.js 404 boundary", async () => {
    routeMocks.getDraft.mockResolvedValue(null);

    await expect(
      DraftDetailPage({
        params: Promise.resolve({ draftId: "missing-draft" }),
        searchParams: Promise.resolve({ from: "/drafts?q=rank" })
      })
    ).rejects.toThrow("NEXT_HTTP_ERROR_FALLBACK;404");

    expect(routeMocks.getDraft).toHaveBeenCalledWith("missing-draft");
    expect(routeMocks.notFound).toHaveBeenCalledOnce();
  });
});
