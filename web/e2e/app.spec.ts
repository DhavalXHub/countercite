import { createHmac } from "node:crypto";
import AxeBuilder from "@axe-core/playwright";
import { expect, test, type BrowserContext, type Page } from "@playwright/test";

const SECRET = "e".repeat(40); // the dummy value from scripts/e2e_server.py

async function signIn(context: BrowserContext, name: "alice" | "admin") {
  const token = `token-${name}`;
  const signature = createHmac("sha256", SECRET).update(token).digest("base64");
  await context.addCookies([
    { name: "better-auth.session_token", value: encodeURIComponent(`${token}.${signature}`), url: "http://localhost:3000" },
  ]);
}

/** A one-page PDF with the given line repeated, enough text to be accepted. */
function smallPdf(line: string) {
  const stream = `BT /F1 10 Tf 14 TL 40 760 Td ${Array(12).fill(`(${line}) Tj`).join(" T* ")} ET`;
  const objects = [
    "<< /Type /Catalog /Pages 2 0 R >>",
    "<< /Type /Pages /Kids [5 0 R] /Count 1 >>",
    "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    `<< /Length ${stream.length} >>\nstream\n${stream}\nendstream`,
    "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 3 0 R >> >> /Contents 4 0 R >>",
  ];
  let out = "%PDF-1.4\n";
  const offsets = objects.map((object, i) => {
    const at = out.length;
    out += `${i + 1} 0 obj\n${object}\nendobj\n`;
    return String(at).padStart(10, "0");
  });
  const xref = out.length;
  out += `xref\n0 ${objects.length + 1}\n0000000000 65535 f \n${offsets.map((o) => `${o} 00000 n \n`).join("")}`;
  out += `trailer\n<< /Size ${objects.length + 1} /Root 1 0 R >>\nstartxref\n${xref}\n%%EOF`;
  return Buffer.from(out, "latin1");
}

/** Load a page and wait until it can respond to typing. */
async function open(page: Page, path: string) {
  await page.goto(path);
  await page.waitForLoadState("networkidle");
}

const LORA = "How does LoRA keep the original weights?";

async function ask(page: Page, question: string) {
  await page.getByRole("textbox", { name: /question|follow-up/i }).fill(question);
  await page.getByRole("button", { name: "Ask", exact: true }).click();
}

test("guest asks, opens a citation and sees how the answer was made", async ({ page }) => {
  await open(page, "/");
  await ask(page, LORA);
  const marker = page.getByRole("button", { name: "Evidence 1" });
  await marker.click();
  await expect(marker).toHaveAttribute("aria-pressed", "true");
  const evidence = page.locator('.evidence[data-active="true"]');
  await expect(evidence).toContainText("Low Rank Adapters");
  await expect(evidence.getByRole("link", { name: /Open the PDF at page 2/ })).toHaveAttribute(
    "href",
    "https://arxiv.org/pdf/1111.00001v1#page=2",
  );
  await page.getByText("How this answer was made").click();
  await expect(page.getByRole("columnheader", { name: "Rerank score" })).toBeVisible();
});

test("an unanswerable question is refused with the closest passages", async ({ page }) => {
  await open(page, "/");
  await ask(page, "What is the boiling point of tungsten?");
  await expect(page.getByText("The selected papers do not answer this question.")).toBeVisible();
});

test("on a phone the evidence opens in a sheet", async ({ page }) => {
  await page.setViewportSize({ width: 375, height: 800 });
  await open(page, "/");
  await ask(page, LORA);
  await page.getByRole("button", { name: "Evidence 1" }).click();
  await expect(page.getByRole("dialog", { name: "Evidence" })).toContainText("Low Rank Adapters");
});

test("compare two papers and export", async ({ page }) => {
  await open(page, "/compare");
  await page.getByRole("checkbox", { name: /Low Rank Adapters/ }).check();
  await page.getByRole("checkbox", { name: /Pruning Networks/ }).check();
  await page.getByRole("button", { name: "Compare", exact: true }).click();
  await expect(page.getByRole("rowheader", { name: "Limitations" })).toBeVisible();
  const download = page.waitForEvent("download");
  await page.getByRole("button", { name: "Download CSV" }).click();
  expect((await download).suggestedFilename()).toBe("comparison.csv");
  await page.getByRole("button", { name: "Find open problems in these papers" }).click();
  await expect(page.getByRole("heading", { name: "Open problems the papers state" })).toBeVisible();
});

test("contradictions show both sides and no winner", async ({ page }) => {
  await open(page, "/contradictions");
  await page.getByRole("checkbox", { name: /Low Rank Adapters/ }).check();
  await page.getByRole("checkbox", { name: /Pruning Networks/ }).check();
  await page.getByRole("button", { name: "Find disagreements" }).click();
  await expect(page.getByRole("heading", { name: "Unclear" })).toBeVisible();
  await expect(page.locator(".evidence")).toHaveCount(2);
});

test("a guest can search but cannot add or reach admin actions", async ({ page }) => {
  await open(page, "/search");
  await page.getByRole("textbox", { name: "Words or a phrase" }).fill("teaching small models");
  await page.getByRole("button", { name: "Search", exact: true }).click();
  await expect(page.getByRole("heading", { name: "Knowledge Distillation" })).toBeVisible();
  await page.getByRole("button", { name: "Add to assistant" }).click();
  await expect(page.getByText("Sign in to do this.")).toBeVisible();
  const admin = await page.request.post("/api/admin/live", { data: { on: false }, headers: { origin: "http://localhost:3000" } });
  expect(admin.status()).toBe(401);
});

test("a signed-in user adds a paper, keeps a chat and deletes the account", async ({ page, context, browserName }) => {
  test.skip(browserName !== "chromium", "changes shared test data, so it runs once");
  await signIn(context, "alice");
  await open(page, "/search");
  await page.getByRole("textbox", { name: "Words or a phrase" }).fill("student and teacher models");
  await page.getByRole("button", { name: "Search", exact: true }).click();
  await page.getByRole("button", { name: "Add to assistant" }).click();
  await page.getByRole("link", { name: "Added: ask about it" }).click();
  await expect(page.getByText("Asking 1 selected paper")).toBeVisible();
  await ask(page, "What does the student model learn from?");
  await expect(page.getByRole("button", { name: "Evidence 1" })).toBeVisible();

  const admin = await page.request.get("/api/admin/usage");
  expect(admin.status()).toBe(403);

  await page.goto("/library");
  await page.getByText("Ask about your own PDF").click();
  await page.locator('input[type="file"]').setInputFiles({
    name: "notes.pdf",
    mimeType: "application/pdf",
    buffer: smallPdf("Our own method freezes every layer except the last one of the network."),
  });
  await page.getByRole("button", { name: "Upload", exact: true }).click();
  await expect(page.getByRole("heading", { name: "notes.pdf" })).toBeVisible();

  await open(page, "/account");
  await expect(page.getByText("What does the student model learn from?")).toBeVisible();
  await page.getByRole("button", { name: "Delete my account" }).click();
  await page.getByRole("button", { name: "Yes, delete everything" }).click();
  await expect(page.getByRole("button", { name: "Sign in" })).toBeVisible();
});

test("the admin can reach admin actions", async ({ page, context }) => {
  await signIn(context, "admin");
  const response = await page.request.get("/api/admin/usage");
  expect(response.status()).toBe(200);
});

test("every view passes the accessibility scan and logs no errors", async ({ page }) => {
  const errors: string[] = [];
  page.on("console", (m) => m.type() === "error" && errors.push(m.text()));
  page.on("pageerror", (e) => errors.push(e.message));
  for (const path of ["/", "/search", "/library", "/compare", "/contradictions", "/evaluation", "/privacy"]) {
    await page.goto(path);
    await page.waitForLoadState("networkidle");
    const { violations } = await new AxeBuilder({ page }).analyze();
    expect(violations.map((v) => `${path} ${v.id}: ${v.nodes[0].target}`)).toEqual([]);
  }
  expect(errors).toEqual([]);
});

test("unknown addresses get a 404 page and security headers are set", async ({ page }) => {
  const response = await page.goto("/nothing-here");
  expect(response!.status()).toBe(404);
  await expect(page.getByRole("heading", { name: "Page not found" })).toBeVisible();
  const home = await page.request.get("/");
  expect(home.headers()["content-security-policy"]).toContain("script-src 'self' 'nonce-");
  expect(home.headers()["x-frame-options"]).toBe("DENY");
  expect(home.headers()["x-content-type-options"]).toBe("nosniff");
  const script = (await home.text()).match(/\/_next\/static\/[^"]+\.js/)![0];
  for (const url of ["/", script, "/api/auth/get-session"]) {
    const headers = (await page.request.get(url)).headers();
    expect(headers["x-content-type-options"], url).toBe("nosniff");
    expect(headers["cross-origin-resource-policy"], url).toBe("same-origin");
  }
});

test("when no live answer is available the page says so and stays usable", async ({ page }) => {
  const errors: string[] = [];
  page.on("pageerror", (e) => errors.push(e.message));
  const result = { unavailable: "You have used today's live questions. Saved examples still work." };
  await page.route("**/api/ask", (route) =>
    route.fulfill({
      contentType: "text/event-stream",
      body: `data: ${JSON.stringify({ type: "done", result })}\n\n`,
    }),
  );
  await open(page, "/");
  await ask(page, LORA);
  await expect(page.getByText("You have used today's live questions.")).toBeVisible();
  await ask(page, "A second question");
  await expect(page.getByRole("textbox", { name: "Ask a follow-up" })).toBeVisible();
  expect(errors).toEqual([]);
});

test("a new answer is brought into view", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 400 });
  await open(page, "/");
  const question = "How does speculative decoding speed up generation without changing the output?";
  await page.getByRole("button", { name: question }).click();
  await expect(page.getByRole("heading", { name: question })).toBeInViewport();
});
