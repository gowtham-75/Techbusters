import { expect, test, type Page } from "@playwright/test";

const t = (page: Page, id: string) => page.locator(`[data-testid="${id}"]:visible`).first();

test("explain, translate, edit and approve a reply", async ({ page }) => {
  await page.goto("/");
  await t(page, "row-conversation-MSG001").click();
  await t(page, "button-floating-saathi").click();

  await expect(t(page, "text-explanation")).toContainText("₹2,450");
  await expect(page.locator('[data-testid^="text-understanding-"]:visible').filter({ hasText: "₹2,450" })).toHaveCount(1);

  await t(page, "lang-hi").click();
  await expect(t(page, "text-explanation")).toContainText("बिजली");

  await t(page, "button-what-next").click();
  await t(page, "action-reply").click();
  await expect(t(page, "input-reply")).not.toHaveValue("");
  await t(page, "input-reply-instruction").fill("make it shorter");
  await t(page, "button-apply-instruction").click();
  await expect(t(page, "input-reply-instruction")).toHaveValue("");

  await t(page, "button-send-reply").click();
  const dialog = t(page, "dialog-reply-confirm");
  await expect(dialog).toBeVisible();
  await expect(dialog).toContainText(/simulated/i);
  await t(page, "button-reply-confirm").click();

  await expect(t(page, "status-reply-sent")).toBeVisible();
  await expect(t(page, "text-reply-result")).toContainText(/simulated outbox/i);
});

test("checks a link without opening it", async ({ page }) => {
  let popups = 0;
  page.on("popup", () => { popups += 1; });
  await page.goto("/");
  await t(page, "row-conversation-MSG003").click();
  await t(page, "button-floating-saathi").click();
  await expect(t(page, "text-scam-category")).toHaveText("Unable to Verify");
  await t(page, "lang-en").click();
  await expect(t(page, "text-explanation")).toContainText("Security assessment: unable to verify");
  await t(page, "button-check-link").click();
  await expect(t(page, "text-url-status")).toHaveText(/UNVERIFIED|SAFE|SUSPICIOUS|DANGEROUS/);
  await t(page, "button-link-done").click();
  await t(page, "button-what-next").click();
  await expect(t(page, "action-reply")).toBeDisabled();
  expect(popups).toBe(0);
});
