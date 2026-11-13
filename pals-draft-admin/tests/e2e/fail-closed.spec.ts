import { expect, test } from "@playwright/test";

test("fails closed without database configuration", async ({ page, request }) => {
  test.skip(
    process.env.PALS_DRAFT_ADMIN_E2E_EXPECT_MISSING_CONFIGURATION !== "1",
    "Runs only against the intentionally unconfigured QA server."
  );

  const readiness = await request.get("/api/ready");
  expect(readiness.status()).toBe(503);
  expect(readiness.headers()["cache-control"]).toBe("no-store");
  expect(await readiness.json()).toEqual({
    status: "not_ready",
    error: {
      kind: "configuration",
      correlation_id: expect.stringMatching(
        /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/
      )
    }
  });

  await page.goto("/drafts");
  const alert = page.getByRole("alert", {
    name: "Database configuration required"
  });
  await expect(alert).toBeVisible();
  await expect(alert).toContainText("Draft inspection is not configured.");
  await expect(alert.getByRole("link", { name: "Retry" })).toHaveAttribute(
    "href",
    "/drafts"
  );
  await expect(page.getByText(/sample data/i)).toHaveCount(0);
});
