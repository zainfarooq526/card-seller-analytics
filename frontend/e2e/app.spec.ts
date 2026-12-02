import { expect, test } from "@playwright/test";
import path from "node:path";
import { fileURLToPath } from "node:url";

const here = path.dirname(fileURLToPath(import.meta.url));
const sampleCsv = path.join(here, "..", "..", "sample_data", "sample_orders.csv");

test("register, import the sample file, see the totals, log out", async ({ page }) => {
  const email = "e2e-" + Date.now() + "@example.com";

  await page.goto("/");
  await page.getByRole("button", { name: "Need an account? Register" }).click();
  await page.getByLabel("Email").fill(email);
  await page.getByLabel("Password").fill("a long password");
  await page.getByRole("button", { name: "Register" }).click();
  await expect(page.getByText("No sales yet")).toBeVisible();

  await page.getByRole("button", { name: "Import" }).click();
  await page.getByLabel("CSV file").setInputFiles(sampleCsv);
  // the sample file's headers are guessed correctly, so the button is enabled straight away
  await page.getByRole("button", { name: "Import 10,000 rows" }).click();
  await expect(page.getByTestId("import-result")).toContainText("10,000 imported, 0 already there, 0 with errors");

  await page.getByRole("button", { name: "Dashboard" }).click();
  await page.getByLabel("Date range").selectOption("all");
  await expect(page.getByText("$598,806")).toBeVisible();
  await expect(page.getByText("10,000", { exact: true })).toBeVisible();

  await page.getByRole("button", { name: "Log out" }).click();
  await expect(page.getByRole("button", { name: "Log in" })).toBeVisible();
});
