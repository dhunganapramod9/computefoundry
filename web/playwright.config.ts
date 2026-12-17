import { defineConfig } from "@playwright/test";
export default defineConfig({
  testDir: "./e2e",
  timeout: 90000,
  use: {
    baseURL: "http://127.0.0.1:8077",
    launchOptions: {
      executablePath: process.env.CHROMIUM_PATH,
      args: ["--enable-unsafe-swiftshader", "--no-sandbox"],
    },
  },
  webServer: {
    command: "cd .. && .venv/bin/uvicorn foundry.api:app --port 8077",
    url: "http://127.0.0.1:8077",
    reuseExistingServer: false,
  },
});
