import { defineConfig, devices } from "@playwright/test";

const python = process.env.PYTHON ?? (process.platform === "win32" ? "..\\.venv\\Scripts\\python.exe" : "uv run python");

export default defineConfig({
  testDir: "e2e",
  workers: 1,
  timeout: 60_000,
  reporter: [["list"]],
  use: { baseURL: "http://localhost:3000", trace: "retain-on-failure" },
  projects: [
    { name: "chromium", use: devices["Desktop Chrome"] },
    { name: "firefox", use: devices["Desktop Firefox"] },
    { name: "webkit", use: devices["Desktop Safari"] },
  ],
  webServer: {
    command: `${python} ../scripts/e2e_server.py`,
    url: "http://localhost:3000/api/health",
    timeout: 180_000,
    reuseExistingServer: false,
  },
});
