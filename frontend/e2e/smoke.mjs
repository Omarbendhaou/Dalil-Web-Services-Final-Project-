import assert from "node:assert/strict";
import { chromium } from "playwright";

const BASE_URL = (process.env.DALIL_E2E_URL || "http://127.0.0.1:5173").replace(/\/+$/, "");
const ADMIN_EMAIL = process.env.DALIL_E2E_ADMIN_EMAIL || "";
const ADMIN_PASSWORD = process.env.DALIL_E2E_ADMIN_PASSWORD || "";

async function main() {
  const browser = await chromium.launch({ headless: true });
  const context = await browser.newContext();
  const page = await context.newPage();

  const consoleErrors = [];
  const pageErrors = [];
  page.on("console", (msg) => {
    if (msg.type() === "error") {
      consoleErrors.push(msg.text());
    }
  });
  page.on("pageerror", (err) => {
    pageErrors.push(String(err));
  });

  // 1. Load catalog and wait for seeded API cards
  await page.goto(BASE_URL, { waitUntil: "networkidle" });
  await page.waitForSelector('[data-testid="catalog-results"]');
  const bodyText = await page.innerText("body");
  assert(
    bodyText.includes("Tunisia National Open Data Portal"),
    "Expected seeded catalog APIs on home page"
  );

  // 2. Switch language to Arabic and verify RTL direction
  await page.selectOption("#header-lang-select", "ar");
  const rtlDir = await page.getAttribute("div[dir]", "dir");
  assert.equal(rtlDir, "rtl", "Expected dir=rtl when Arabic is active");
  await page.selectOption("#header-lang-select", "en");

  // 3. Register a new account and verify token storage stays out of localStorage across reload
  const uniqueEmail = `e2e-user-${Date.now()}@dalil.tn`;
  await page.goto(`${BASE_URL}/auth`, { waitUntil: "networkidle" });
  await page.getByRole("tab", { name: "Create Account" }).click();
  await page.fill("#auth-email", uniqueEmail);
  await page.fill("#auth-password", "E2ePass1122");
  await page.getByRole("button", { name: "Create Account" }).click();

  await page.waitForSelector(`text=${uniqueEmail}`);
  const storedKeys = await page.evaluate(() => ({
    accessToken: window.localStorage.getItem("dalil_access_token"),
    refreshToken: window.localStorage.getItem("dalil_refresh_token"),
    user: window.localStorage.getItem("dalil_user"),
  }));
  assert.equal(storedKeys.accessToken, null, "access_token must not be in localStorage");
  assert.equal(storedKeys.refreshToken, null, "refresh_token must not be in localStorage");
  assert(storedKeys.user && storedKeys.user.includes(uniqueEmail), "Expected dalil_user in localStorage");

  // Reload page: HttpOnly refresh cookie restores session seamlessly
  await page.reload({ waitUntil: "networkidle" });
  await page.waitForSelector(`text=${uniqueEmail}`);

  // 4. Submit a Missing-API request and verify Postgres persistence across reload
  const missingQuery = `STEG E2E Billing API ${Date.now()}`;
  await page.goto(`${BASE_URL}/missing-apis`, { waitUntil: "networkidle" });
  await page.fill("#missing-api-input", missingQuery);
  await page.getByRole("button", { name: "Submit Request" }).click();
  await page.waitForSelector(`text=${missingQuery}`);
  await page.reload({ waitUntil: "networkidle" });
  await page.waitForSelector(`text=${missingQuery}`);

  // 5. Inspect Dalil Self-Check detail page + REST Doctor score
  await page.goto(`${BASE_URL}/apis/dalil-catalog-api`, { waitUntil: "networkidle" });
  const detailText = await page.innerText("body");
  assert(detailText.includes("REST Doctor"), "Expected REST Doctor card on detail page");

  // 6. Optional admin E2E check when CI admin env is configured
  if (ADMIN_EMAIL && ADMIN_PASSWORD) {
    await page.getByRole("button", { name: "Sign Out" }).click();
    await page.getByRole("link", { name: "Sign In" }).waitFor();
    await page.getByRole("link", { name: "Sign In" }).click();
    await page.waitForSelector("#auth-email");
    await page.fill("#auth-email", ADMIN_EMAIL);
    await page.fill("#auth-password", ADMIN_PASSWORD);
    await page.getByRole("button", { name: "Sign In" }).click();
    await page.waitForSelector(`text=${ADMIN_EMAIL}`);

    await page.goto(`${BASE_URL}/admin`, { waitUntil: "networkidle" });
    await page.getByRole("tab", { name: "Users & Roles" }).click();
    await page.waitForSelector(`text=${uniqueEmail}`);
  }

  // 7. Unknown route renders 404 fallback
  await page.goto(`${BASE_URL}/does-not-exist-e2e`, { waitUntil: "networkidle" });
  const notFoundText = await page.innerText("body");
  assert(notFoundText.includes("Page not found"), "Expected 404 fallback page");

  // 8. OpenAPI docs proxy check through Nginx (with Swagger UI CSP allowance)
  const docsResp = await page.request.get(`${BASE_URL}/docs`);
  assert.equal(docsResp.status(), 200, "Expected /docs proxy to return 200");
  const docsCsp = docsResp.headers()["content-security-policy"] || "";
  assert(
    docsCsp.includes("cdn.jsdelivr.net"),
    "Expected /docs location CSP to allow Swagger UI CDN assets"
  );

  assert.equal(pageErrors.length, 0, `Unexpected page errors: ${pageErrors.join("; ")}`);
  assert.equal(consoleErrors.length, 0, `Unexpected console errors: ${consoleErrors.join("; ")}`);

  await browser.close();
  console.log("PLAYWRIGHT_E2E_PASSED");
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
