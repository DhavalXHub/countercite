// Screenshots at the four widths, light and dark. Run with both local servers up:
//   node screenshots.mjs OUT_DIR
import { chromium } from "@playwright/test";

const out = process.argv[2] ?? "shots";
const base = process.env.BASE_URL ?? "http://localhost:3000";
const browser = await chromium.launch();
const problems = [];

for (const scheme of ["light", "dark"]) {
  for (const width of [375, 768, 1440, 1920]) {
    const page = await browser.newPage({ viewport: { width, height: 900 }, colorScheme: scheme });
    page.on("console", (m) => m.type() === "error" && problems.push(`${width} ${scheme}: ${m.text()}`));
    const shot = async (name) => {
      await page.screenshot({ path: `${out}/${name}-${width}-${scheme}.png` });
      const overflow = await page.evaluate(() => document.documentElement.scrollWidth - innerWidth);
      if (overflow > 0) problems.push(`${name} ${width}: scrolls sideways by ${overflow}px`);
    };
    await page.goto(base, { waitUntil: "networkidle" });
    await shot("ask-empty");
    await page.getByRole("textbox", { name: /question/i }).fill("How does QLoRA cut the memory needed for fine-tuning?");
    await page.getByRole("button", { name: "Ask", exact: true }).click();
    await page.getByText("How this answer was made").waitFor({ timeout: 60000 });
    await page.getByRole("button", { name: "Evidence 1" }).first().hover();
    await shot("ask-answer");
    for (const view of ["library", "search", "compare", "evaluation"]) {
      await page.goto(`${base}/${view}`, { waitUntil: "networkidle" });
      await shot(view);
    }
    await page.close();
  }
}
await browser.close();
console.log(problems.length ? [...new Set(problems)].join("\n") : "no console errors or sideways scroll");
