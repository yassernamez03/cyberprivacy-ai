import { defineConfig } from "@playwright/test";
export default defineConfig({
  testDir: "tests",
  timeout: 120000,
  workers: 1,
  use: {
    baseURL: "http://127.0.0.1:5173",
    channel: process.env.CHROME_CHANNEL || undefined,
  },
  webServer: process.env.TEST_COMPOSE
    ? undefined
    : [
        {
          command:
            (process.platform === "win32"
              ? ".venv\\Scripts\\python.exe"
              : ".venv/bin/python") +
            " -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000 --no-access-log",
          cwd: "..",
          url: "http://127.0.0.1:8000/api/v1/health",
          reuseExistingServer: true,
          timeout: 120000,
          env: { HF_HUB_OFFLINE: "1" },
        },
        {
          command: "npm run dev",
          url: "http://127.0.0.1:5173",
          reuseExistingServer: true,
          timeout: 90000,
        },
      ],
});
