// Runs every browser test in turn against a running stack. See README.md.
import { launch, requireAdmin, Report } from "./helpers.mjs";

requireAdmin();
const only = process.argv[2];
const suites = ["admin", "contest", "game", "exam", "survey", "images", "library"].filter((name) => !only || name === only);

const browser = await launch();
let failed = 0;
for (const name of suites) {
  const report = new Report(name);
  try {
    await (await import(`./${name}.e2e.mjs`)).default(browser, report);
  } catch (error) {
    report.failed += 1;
    // Every open page as it was when the suite stopped: uploaded by CI with the other screenshots.
    let shot = 0;
    for (const context of browser.contexts())
      for (const p of context.pages())
        await p.screenshot({ path: `test-results/${name}-${(shot += 1)}.png`, fullPage: true }).catch(() => undefined);
    // The first lines name the locator that was waited for: enough to find the step in CI logs.
    console.log(`FAIL ${name} stopped: ${error.message.split("\n").filter(Boolean).slice(0, 12).join("\n  ")}`);
  }
  if (report.errors.length > 0) {
    report.failed += 1;
    console.log("FAIL unexpected browser errors:\n  " + report.errors.join("\n  "));
  }
  failed += report.failed;
}
await browser.close();
console.log(failed === 0 ? "\nALL OK" : `\n${failed} FAILED`);
process.exit(failed === 0 ? 0 : 1);
