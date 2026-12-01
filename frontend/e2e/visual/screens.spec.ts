// Key screens in both languages. A failure means the screen looks different: if the change is
// intended, the owner reviews the new screenshots (make visual-update) before they are committed.
import { expect, test, type Page } from "@playwright/test";

const PHONE = { width: 390, height: 844 };
const DESKTOP = { width: 1280, height: 800 };
const LOCALES = ["ru", "ky"] as const;

async function open(page: Page, baseURL: string | undefined, path: string, locale: string) {
  await page.context().addCookies([{ name: "NEXT_LOCALE", value: locale, url: baseURL ?? "" }]);
  await page.goto(path);
  await page.evaluate(() => document.fonts.ready);
}

for (const locale of LOCALES) {
  test(`player join, phone, ${locale}`, async ({ page, baseURL }) => {
    await page.setViewportSize(PHONE);
    await open(page, baseURL, "/", locale);
    await expect(page).toHaveScreenshot(`join-phone-${locale}.png`);
  });

  test(`staff login, desktop, ${locale}`, async ({ page, baseURL }) => {
    await page.setViewportSize(DESKTOP);
    await open(page, baseURL, "/login", locale);
    await expect(page).toHaveScreenshot(`login-desktop-${locale}.png`);
  });
}

test("design kitchen sink, desktop, ru", async ({ page, baseURL }) => {
  await page.setViewportSize(DESKTOP);
  await open(page, baseURL, "/design", "ru");
  await expect(page).toHaveScreenshot("design-desktop-ru.png", { fullPage: true });
});
