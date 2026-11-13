import { expect, test } from "@playwright/test";

test("reports readiness and resets literal wildcard filters", async ({
  page,
  request
}) => {
  const readiness = await request.get("/api/ready");
  expect(readiness.status()).toBe(200);
  await expect(readiness.json()).resolves.toMatchObject({
    status: "ready",
    checks: {
      database: true,
      schema: true
    }
  });

  await page.goto("/drafts");
  await expect(page.getByRole("heading", { name: "Drafts" })).toBeVisible();

  const search = page.getByRole("searchbox", { name: "Search" });
  await search.fill("%_");
  await page.getByRole("button", { name: "Apply" }).click();
  await expect(page).toHaveURL((url) => url.searchParams.get("q") === "%_");

  await page.getByRole("link", { name: "Reset" }).click();
  await expect(page).toHaveURL((url) => url.pathname === "/drafts" && !url.search);
  await expect(page.getByRole("searchbox", { name: "Search" })).toHaveValue("");
});

test("opens a draft detail and returns to its list context", async ({ page }) => {
  await page.goto("/drafts");

  const firstResult = page.getByRole("row").nth(1);
  const statementLink = firstResult.getByRole("link").first();
  const statement = await statementLink.innerText();
  await statementLink.click();

  await expect(page.getByRole("heading", { level: 1, name: statement })).toBeVisible();
  await expect(
    page.getByRole("heading", { level: 2, name: "OpenMath", exact: true })
  ).toBeVisible();
  const meaningTab = page.getByRole("tab", { name: "Meaning" });
  const xmlTab = page.getByRole("tab", { name: "XML" });
  const structureTab = page.getByRole("tab", { name: "Structure" });
  await expect(meaningTab).toHaveAttribute("aria-selected", "true");
  await expect(page.getByLabel("OpenMath meaning")).toBeVisible();
  await expect(page.getByLabel("Type context")).toBeVisible();
  await meaningTab.focus();
  await meaningTab.press("ArrowRight");
  await expect(structureTab).toBeFocused();
  await expect(structureTab).toHaveAttribute("aria-selected", "true");
  await expect(page.getByLabel("OpenMath structure")).toBeVisible();
  await xmlTab.click();
  await expect(page.getByLabel("Formatted OpenMath XML")).toContainText("<OMOBJ");
  await expect(page.getByRole("heading", { name: "Strategy" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Sketch steps" })).toBeVisible();

  await page.getByRole("link", { name: "Drafts" }).click();
  await expect(page).toHaveURL((url) => url.pathname === "/drafts");
  await expect(page.getByRole("link", { name: statement })).toBeVisible();
});

test("keeps mobile search usable with the keyboard visible", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/drafts");
  await expect(page.locator("html")).toHaveAttribute("lang", "ja");

  const firstResult = page.getByRole("row").nth(1);
  const draftId = await firstResult.locator("code").innerText();
  const search = page.getByRole("searchbox", { name: "Search" });
  await search.focus();

  await page.setViewportSize({ width: 390, height: 430 });
  await expect(search).toBeFocused();
  await expect(search).toBeInViewport();
  await expect(page.getByRole("button", { name: "Apply" })).toBeInViewport();

  await search.fill(draftId);
  await search.press("Enter");
  await expect(page).toHaveURL((url) => url.searchParams.get("q") === draftId);
  await expect(page.getByRole("row", { name: new RegExp(draftId, "i") })).toBeVisible();
});
