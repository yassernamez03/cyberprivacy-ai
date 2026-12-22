import { test, expect } from "@playwright/test";
import { readFileSync } from "node:fs";

test("localized shell, paste, reload, session cleanup", async ({ page }) => {
  await page.emulateMedia({ colorScheme: "dark" });
  await page.addInitScript(() => localStorage.setItem("theme", "dark"));
  await page.goto("/scan");
  await expect(page.getByText("Drop a file here")).toBeVisible();
  const root = page.locator("html");
  await expect(root).toHaveCSS("color-scheme", "light");
  await expect(root).toHaveCSS("background-color", "rgb(248, 234, 220)");
  await expect(page.locator("aside")).toHaveCSS(
    "background-color",
    "rgb(9, 37, 28)",
  );
  await expect(page.getByRole("button", { name: "Theme" })).toHaveCount(0);
  for (const [width, height] of [
    [1440, 900],
    [1100, 770],
    [820, 900],
    [390, 844],
  ]) {
    await page.setViewportSize({ width, height });
    await expect
      .poll(() => page.evaluate(() => document.documentElement.scrollWidth))
      .toBeLessThanOrEqual(width);
    await page.screenshot({
      path: "../tmp/home" + width + ".png",
      fullPage: true,
    });
  }
  await page.getByText("FR", { exact: true }).click();
  await page.goto("/settings");
  await expect(page.getByRole("heading", { name: "Langue" })).toBeVisible();
  await expect(page.getByLabel("Apparence")).toHaveCount(0);
  await page.goto("/scan");
  await expect(page.getByText("Déposez un fichier ici")).toBeVisible();
  await page.screenshot({ path: "../tmp/fr-mobile.png", fullPage: true });
  await page.getByText("Coller du texte").click();
  await page.getByRole("textbox").fill("Été 😀 — dossier fictif");
  await page.getByText("Importer le texte").click();
  await expect(page.getByText("Été 😀 — dossier fictif")).toBeVisible();
  await page.reload();
  await expect(page.getByText("Été 😀 — dossier fictif")).toBeVisible();
  await page.getByLabel("Effacer la session").click();
  await page.keyboard.press("Escape");
  await page.getByLabel("Effacer la session").click();
  await page.getByRole("button", { name: "Effacer", exact: true }).click();
  await expect(page.getByText("Déposez un fichier ici")).toBeVisible();
  expect(await page.evaluate(() => Object.keys(localStorage).sort())).toEqual([
    "lang",
  ]);
});
test("real review, correction, approval, export and chat", async ({ page }) => {
  await page.goto("/scan");
  await page.getByRole("button", { name: /Support request/ }).click();
  await page.getByText("Scan document").click({ timeout: 12000 });
  await expect(page.getByRole("button", { name: "TXT" })).toBeDisabled();
  await expect(page.locator(".entity").first()).toBeVisible();
  await page.screenshot({ path: "../tmp/review.png", fullPage: true });
  await page.getByText("Reject pending").click();
  await page
    .getByRole("dialog")
    .getByRole("button", { name: "Reject suggestions" })
    .click();
  const source = await page.locator(".panes pre").first().innerText();
  for (const [value, type] of [
    ["Nora Bellwood", "PERSON"],
    ["nora@example.org", "EMAIL"],
    ["ID-246810", "IDENTIFIER"],
  ]) {
    await page.getByText("Add selection").click();
    const row = page.locator(".entity").last();
    await row.getByLabel("Type").selectOption(type);
    await row.getByLabel("Start").fill(String(source.indexOf(value)));
    await row
      .getByLabel("End")
      .fill(String(source.indexOf(value) + value.length));
  }
  let failedOnce = false;
  await page.route("**/residual-check", async (route) => {
    if (failedOnce) return route.continue();
    failedOnce = true;
    await route.fulfill({ status: 503, json: { error: { code: "ner" } } });
  });
  const check = page.getByRole("button", { name: "Check redactions" });
  await check.click();
  await expect(page.getByRole("alert")).toContainText(
    "Train the detector first.",
  );
  await expect(page.getByText("Masked preview", { exact: true })).toBeVisible();
  await expect(page.locator(".panes pre").last()).toContainText("[EMAIL_01]");
  await expect(page.getByRole("button", { name: "TXT" })).toBeDisabled();
  await check.click();
  await expect(page.getByText(/Residual flags/)).toBeVisible();
  for (const box of await page.getByRole("checkbox").all()) await box.check();
  await page.getByText("Approve reviewed text").click();
  const pending = page.waitForEvent("download");
  await page.getByRole("link", { name: "TXT" }).click();
  const txt = readFileSync(await (await pending).path(), "utf8");
  expect(txt).not.toMatch(/Nora|Bellwood|@|246810/);
  expect(txt).toContain("Friday");
  await page.getByText("Open chat").click();
  await expect(
    page.getByRole("heading", { name: "Approved text" }),
  ).toBeVisible();
  await page
    .getByRole("textbox", { name: "Question" })
    .fill("Which day is the workshop?");
  await page.getByText("Send locally").click();
  await expect(page.locator("article pre").first()).toBeVisible({
    timeout: 90000,
  });
  await page.getByText(/Sent payload/).click();
  await expect(page.locator(".code")).not.toContainText("Nora");
  await page.screenshot({ path: "../tmp/chat.png", fullPage: true });
  await page.getByText("Reports", { exact: true }).click();
  await expect(page.getByText("Session report")).toBeVisible();
  await page.getByRole("link", { name: "Model Evaluation" }).click();
  await expect(page.getByText(/Exact spans/)).toBeVisible();
  const ner = JSON.parse(
    readFileSync("../artifacts/release/metrics/ner.json", "utf8"),
  );
  const pct = (n: number) => (100 * n).toFixed(1) + "%";
  await expect(page.locator("table").first()).toContainText(
    pct(ner.results.B.micro.f1),
  );
  await expect(page.locator("table").first()).toContainText(
    pct(ner.results.hybrid.micro.f1),
  );
  await expect(page.getByText(/Fully fine-tuned/)).toBeVisible();
  await page.screenshot({ path: "../tmp/evaluation.png", fullPage: true });
  await page.getByText("Prompts", { exact: true }).click();
  await expect(page.getByText(/Validation choice/)).toBeVisible();
  const prompts = JSON.parse(
    readFileSync("../artifacts/release/metrics/prompts.json", "utf8"),
  );
  await expect(page.locator("table").nth(1)).toContainText(
    pct(prompts.metrics.test.B.accuracy),
  );
});

test("French PDF on mobile, manual name, checked local question", async ({
  page,
}) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/scan");
  await page.getByText("FR", { exact: true }).click();
  await page
    .locator("input[type=file]")
    .setInputFiles("../samples/fr/avis.pdf");
  await page.getByText("Analyser le document").click();
  await expect(page.getByText("Vérifier les entités")).toBeVisible();
  expect(
    await page.evaluate(() => document.documentElement.scrollWidth),
  ).toBeLessThanOrEqual(390);
  await page.screenshot({ path: "../tmp/mobile-review.png", fullPage: true });
  await page.getByText("Accepter les suggestions").click();
  await page
    .getByRole("dialog")
    .getByRole("button", { name: "Marquer pour le masquage" })
    .click();
  if (
    !(await page.locator(".entity").filter({ hasText: "Léa Mirabel" }).count())
  ) {
    await page.getByText("Ajouter la sélection").click();
    const row = page.locator(".entity").last();
    await row.getByLabel("Début").fill("11");
    await row.getByLabel("Fin").fill("22");
  }
  await page.getByText("Vérifier les masquages", { exact: true }).click();
  await page.getByText("Approuver le texte vérifié").click();
  await page.getByText("Ouvrir le chat").click();
  await expect(page.getByText(/Léa Mirabel/)).toHaveCount(0);
  await page
    .getByRole("textbox", { name: "Question" })
    .fill("Quel jour aura lieu la réunion ?");
  await page.getByText("Envoyer en local").click();
  await expect(page.locator("article pre").first()).toBeVisible({
    timeout: 60000,
  });
  await page.screenshot({ path: "../tmp/mobile-chat.png", fullPage: true });
  await page.getByText("Effacer le chat").click();
  await expect(page.locator("article")).toHaveCount(0);
});

test("batch keeps approval separate and creates a fresh PDF", async ({
  page,
}) => {
  const external: string[] = [];
  await page.route("**/*", async (route) => {
    const url = new URL(route.request().url());
    if (
      url.hostname !== "127.0.0.1" &&
      ["http:", "https:"].includes(url.protocol)
    ) {
      external.push(url.hostname);
      await route.abort();
    } else await route.continue();
  });
  await page.goto("/scan");
  await page
    .locator("input[type=file]")
    .setInputFiles(["../samples/fr/avis.pdf", "../samples/en/support.txt"]);
  await page.getByLabel("Sensitivity").selectOption("review");
  await page.getByText("Scan document", { exact: true }).click();
  await expect(page.getByText(/Active preset · High recall/)).toBeVisible();
  await page.getByText("Accept pending").click();
  await page
    .getByRole("dialog")
    .getByRole("button", { name: "Mark for redaction" })
    .click();
  const nested = page
    .locator(".entity")
    .filter({ hasText: "Overlap" })
    .filter({ hasText: "842" })
    .filter({ hasNotText: "ID-" });
  if (await nested.count()) {
    await expect(
      page.getByRole("button", { name: "Check redactions" }),
    ).toBeDisabled();
    await nested.getByLabel("Decision").selectOption("rejected");
  }
  await expect(
    page.getByRole("button", { name: /2 · support/ }),
  ).toBeDisabled();
  await page.getByRole("button", { name: "Check redactions" }).click();
  await page.getByText("Approve reviewed text").click();
  const download = page.waitForEvent("download");
  await page.getByRole("button", { name: "PDF", exact: true }).click();
  const file = await download;
  expect(file.suggestedFilename()).toBe("sanitized.pdf");
  await file.saveAs("../tmp/sanitized.pdf");
  await page.getByRole("button", { name: /2 · support/ }).click();
  await expect(page.getByText("Scan document", { exact: true })).toBeVisible();
  await expect(page.getByText("Open chat")).toHaveCount(0);
  await page.getByRole("button", { name: /1 · avis/ }).click();
  await expect(page.getByText("Open chat")).toBeVisible();
  await page.reload();
  await expect(page.getByText("Open chat")).toBeVisible();
  expect(external).toEqual([]);
});

test("review confirmations preserve edits on cancel and reset on rescan", async ({
  page,
}) => {
  await page.goto("/scan");
  await page.getByRole("button", { name: /Support request/ }).click();
  await page
    .getByRole("button", { name: "Scan document", exact: true })
    .click();
  const accept = page.getByRole("button", { name: "Accept pending" });
  const acceptDialog = page.getByRole("dialog", {
    name: "Accept pending suggestions?",
  });
  const decision = page.getByRole("combobox", { name: "Decision" }).first();
  await accept.click();
  await expect(
    acceptDialog.getByRole("button", { name: "Cancel" }),
  ).toBeFocused();
  await page.keyboard.press("Escape");
  await expect(acceptDialog).toBeHidden();
  await expect(accept).toBeFocused();
  await expect(decision).toHaveValue("pending");

  await accept.click();
  await acceptDialog
    .getByRole("button", { name: "Mark for redaction" })
    .click();
  await expect(decision).toHaveValue("accepted");
  await expect(
    page.getByRole("button", { name: "Check redactions" }),
  ).toBeEnabled();

  const rescan = page.getByRole("button", { name: "Rescan", exact: true });
  const rescanDialog = page.getByRole("dialog", {
    name: "Rescan this document?",
  });
  await page.getByLabel("Sensitivity").selectOption("review");
  await rescan.click();
  await rescanDialog.getByRole("button", { name: "Cancel" }).click();
  await expect(rescan).toBeFocused();
  await expect(decision).toHaveValue("accepted");
  await expect(page.getByText(/Active preset · Standard/)).toBeVisible();

  await rescan.click();
  await rescanDialog.getByRole("button", { name: "Start rescan" }).click();
  await expect(page.getByText(/Active preset · High recall/)).toBeVisible();
  await expect(decision).toHaveValue("pending");
});

test("chat previews on demand and requires consent to send a masked question", async ({
  page,
}) => {
  await page.goto("/scan");
  await page.getByRole("button", { name: /Support request/ }).click();
  await page
    .getByRole("button", { name: "Scan document", exact: true })
    .click();
  await page.getByRole("button", { name: "Accept pending" }).click();
  await page
    .getByRole("dialog")
    .getByRole("button", { name: "Mark for redaction" })
    .click();
  await page.getByRole("button", { name: "Check redactions" }).click();
  await page.getByText("Approve reviewed text").click();
  await page.getByText("Open chat").click();

  let sends = 0;
  page.on("request", (request) => {
    if (new URL(request.url()).pathname === "/api/v1/chat/messages") sends++;
  });
  const question = page.getByRole("textbox", { name: "Question" });
  await question.fill("Which day is the workshop?");
  await page.getByRole("button", { name: "Preview request" }).click();
  await expect(page.locator(".code")).toBeVisible();
  await expect(page.locator(".code")).not.toContainText("Nora Bellwood");
  expect(sends).toBe(0);

  await question.fill(
    "Which day is the workshop? Contact me at test@example.org.",
  );
  await expect(page.locator(".code")).toHaveCount(0);
  await page.getByRole("button", { name: "Send locally" }).click();
  await expect(page.getByText("Confirm masked wording")).toBeVisible();
  await expect(
    page.getByText("Which day is the workshop? Contact me at [EMAIL_01].", {
      exact: true,
    }),
  ).toBeVisible();
  expect(sends).toBe(0);
  await page.getByRole("button", { name: "Send masked question" }).click();
  await expect.poll(() => sends).toBe(1);
  await expect(page.locator("article pre").first()).toBeVisible();
  await expect(page.locator("article")).not.toContainText("test@example.org");
});
