// Render the SVGs listed in render_jobs.json to PNG with headless Chromium.
//   node scripts/render_icons.mjs
import { readFileSync } from "node:fs";
import { createRequire } from "node:module";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const require = createRequire(import.meta.url);
const { chromium } = require("playwright");

const here = dirname(fileURLToPath(import.meta.url));
const jobs = JSON.parse(readFileSync(join(here, "render_jobs.json"), "utf8"));

const browser = await chromium.launch();
const page = await browser.newPage();
for (const job of jobs) {
  const svg = readFileSync(job.svg, "utf8");
  await page.setViewportSize({ width: job.width, height: job.height });
  await page.setContent(
    `<html><body style="margin:0;background:transparent">` +
      svg.replace(/width="\d+" height="\d+"/, `width="${job.width}" height="${job.height}"`) +
      `</body></html>`,
  );
  await page.evaluate(() => document.fonts.ready);
  await page.screenshot({ path: job.png, omitBackground: true, clip: { x: 0, y: 0, width: job.width, height: job.height } });
}
await browser.close();
console.log(`Rendered ${jobs.length} PNGs`);
