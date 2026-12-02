/// <reference types="vitest" />
import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

export default defineConfig(({ mode }) => ({
  plugins: [react()],
  // the demo build is served from https://<user>.github.io/card-seller-analytics/
  base: mode === "demo" ? "/card-seller-analytics/" : "/",
  server: {
    // same origin as the API in dev, so the session cookie just works
    proxy: { "/api": "http://localhost:8000" },
  },
  preview: {
    proxy: { "/api": "http://localhost:8000" },
  },
  test: {
    environment: "jsdom",
    globals: true,
    setupFiles: "./src/setupTests.ts",
    exclude: ["e2e/**", "node_modules/**"],
  },
}));
