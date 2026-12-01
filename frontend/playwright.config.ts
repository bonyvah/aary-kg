// Visual snapshots: screenshots of key screens compared with the committed ones in
// e2e/visual/__screenshots__. Always run through the Playwright image (`make visual`), so the fonts
// and the renderer are the same on every machine and in CI. See e2e/README.md.
import { defineConfig } from "@playwright/test";

export default defineConfig({
  testDir: "e2e/visual",
  snapshotPathTemplate: "{testDir}/__screenshots__/{arg}{ext}",
  fullyParallel: true,
  retries: 0,
  reporter: [["list"]],
  use: {
    baseURL: process.env.E2E_BASE_URL ?? "http://localhost:3000",
  },
  expect: {
    // Anti-aliasing noise only: a moved button or a changed color is far above this.
    toHaveScreenshot: { maxDiffPixelRatio: 0.002, animations: "disabled", caret: "hide" },
  },
});
