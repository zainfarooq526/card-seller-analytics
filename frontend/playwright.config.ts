import { defineConfig } from "@playwright/test";

// The API has to be running on :8000 first (make dev, or see the e2e job in CI).
export default defineConfig({
  testDir: "./e2e",
  timeout: 60_000,
  use: { baseURL: "http://localhost:5173" },
  webServer: {
    command: "npm run dev",
    url: "http://localhost:5173",
    reuseExistingServer: true,
  },
});
