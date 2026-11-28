import { chromium } from "playwright";
import { resolve } from "node:path";
import { pathToFileURL } from "node:url";
const browser = await chromium.launch({
  channel: process.env.CHROME_CHANNEL || undefined,
});
try {
  const page = await browser.newPage();
  await page.goto(pathToFileURL(resolve("../docs/report.html")).href);
  await page.emulateMedia({ media: "print" });
  const margins = await page
    .locator("section")
    .evaluateAll((els) =>
      els.map((el) =>
        Math.round(
          el.getBoundingClientRect().bottom -
            el.lastElementChild.getBoundingClientRect().bottom,
        ),
      ),
    );
  console.log("Bottom space in CSS pixels", margins);
  if (margins.some((m) => m < 85)) throw Error("Check footer clearance");
  await page.pdf({
    path: "../docs/technical-report.pdf",
    preferCSSPageSize: true,
    printBackground: true,
  });
} finally {
  await browser.close();
}
