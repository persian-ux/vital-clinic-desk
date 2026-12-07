import { test, expect } from "@playwright/test";
import { readFileSync } from "node:fs";
const credentials = Object.fromEntries(
  readFileSync(new URL("../../.demo_credentials.txt", import.meta.url), "utf8")
    .split("\n")
    .filter((s) => s.includes(" : "))
    .map((s) => s.split(" : ").map((v) => v.trim())),
);
const stamp = Date.now();
let patientId, appointmentId, otherPatientId;
async function login(page, user = "demo.owner") {
  await page.goto("/login/");
  await page.getByLabel("Username", { exact: true }).fill(user);
  await page.getByLabel("Password", { exact: true }).fill(credentials[user]);
  await page.getByRole("button", { name: "Sign in securely" }).click();
  await expect(
    page.getByRole("heading", { name: "Clinic overview", exact: true }),
  ).toBeVisible();
  const data = await page.request.get("/api/clinic/").then((r) => r.json());
  expect(data.context.org.is_demo).toBe(true); // Never mutate a real clinic in E2E tests.
}
async function first(select) {
  await expect(select).toBeVisible();
  const value = await select
    .locator("option")
    .evaluateAll((nodes) => nodes.find((n) => n.value)?.value);
  await select.selectOption(value);
  return value;
}
async function checkNoOverflow(page) {
  await expect
    .poll(() =>
      page.evaluate(
        () => document.documentElement.scrollWidth <= innerWidth + 1,
      ),
    )
    .toBe(true);
}
test.describe.configure({ mode: "serial" });
test("production login and workspace screens, headers, and responsive navigation", async ({
  page,
}) => {
  const errors = [];
  page.on("pageerror", (e) => errors.push(e.message));
  const response = await page.goto("/login/");
  const csp = response.headers()["content-security-policy"];
  expect(csp).toContain("'nonce-");
  expect(csp).not.toContain("unsafe-inline");
  expect(csp).not.toContain("unsafe-eval");
  expect(response.headers()["x-frame-options"]).toBe("DENY");
  await login(page);
  const paths = [
    "/",
    "/appointments/",
    "/calendar/",
    "/calendar/?view=week",
    "/patients/",
    "/recalls/",
    "/carebot/",
    "/communications/",
    "/billing/",
    "/reports/",
    "/directory/doctors/",
    "/directory/services/",
    "/directory/branches/",
    "/directory/rooms/",
    "/directory/hours/",
    "/directory/leave/",
    "/directory/knowledge/",
    "/team/",
    "/audit/",
    "/settings/",
    "/help/",
    "/security/",
    "/patients/new/",
    "/appointments/new/",
    "/recalls/new/",
    "/import/patients/",
    "/directory/doctors/new/",
    "/directory/hours/new/",
  ];
  for (const path of paths) {
    await test.step(path, async () => {
      await page.goto(path);
      await expect(page.locator(".page-heading h1")).toBeVisible();
      await expect(
        page.getByText("Screen unavailable", { exact: true }),
      ).toHaveCount(0);
    });
  }
  await page.goto("/");
  await expect(
    page.getByRole("heading", { name: "Clinic overview", exact: true }),
  ).toBeVisible();
  await page.screenshot({
    path: "test-results/dashboard-desktop.png",
    fullPage: true,
  });
  await page.setViewportSize({ width: 390, height: 844 });
  await checkNoOverflow(page);
  await page.getByRole("button", { name: "Toggle navigation" }).click();
  await expect(page.locator(".sidebar")).toBeVisible();
  await page.keyboard.press("Escape");
  await expect(
    page.getByRole("button", { name: "Toggle navigation" }),
  ).toHaveAttribute("aria-expanded", "false");
  await page.screenshot({
    path: "test-results/dashboard-mobile.png",
    fullPage: true,
  });
  expect(errors).toEqual([]);
});
test("patient creation, escaping XSS, validation, search and form updates", async ({
  page,
}) => {
  await login(page);
  await page.goto("/patients/new/");
  const name = `React patient ${stamp} <img src=x onerror="window.__xss=1">`;
  await page.getByLabel("Name *", { exact: true }).fill(name);
  await page.getByLabel("Phone", { exact: true }).fill("bad-number");
  await page.getByRole("button", { name: "Save changes" }).click();
  await expect(
    page.getByText("Enter a valid phone number including country code."),
  ).toBeVisible();
  await page.getByLabel("Phone", { exact: true }).fill("+923000000099");
  await page.getByRole("button", { name: "Save changes" }).click();
  await expect(
    page.getByRole("heading", { name, exact: true }).first(),
  ).toBeVisible();
  patientId = Number(new URL(page.url()).pathname.split("/")[2]);
  expect(await page.evaluate(() => window.__xss)).toBeUndefined();
  expect(await page.locator('img[src="x"]').count()).toBe(0);
  await page.getByRole("link", { name: "Edit patient information" }).click();
  await page.getByLabel("Guardian", { exact: true }).fill("Fictional guardian");
  await page.getByRole("button", { name: "Save changes" }).click();
  await expect(
    page.getByText("Fictional guardian", { exact: true }),
  ).toBeVisible();
  await page.goto("/patients/?q=" + encodeURIComponent("' OR 1=1 --"));
  await expect(page.getByText("No records in this selection.")).toBeVisible();
});
test("available slots, booking, invoice payment, PDF, CSV and XLSX downloads", async ({
  page,
}) => {
  await login(page);
  await page.goto(`/appointments/new/?patient=${patientId}`);
  await first(page.locator('[name="branch"]'));
  await first(page.locator('[name="doctor"]'));
  await first(page.locator('[name="service"]'));
  const day = new Date(Date.now() + 8 * 86400000).toISOString().slice(0, 10);
  await page.locator('[name="start"]').fill(day + "T09:00");
  await page.getByRole("button", { name: "Find available times" }).click();
  await page.locator("#slot-results button").first().click();
  await page.getByRole("button", { name: "Save changes" }).click();
  await expect(
    page.getByRole("heading", { name: "Appointment details", exact: true }),
  ).toBeVisible();
  appointmentId = Number(new URL(page.url()).pathname.split("/")[2]);
  const [slip] = await Promise.all([
    page.waitForEvent("download"),
    page.getByRole("link", { name: "Appointment slip", exact: true }).click(),
  ]);
  expect(slip.suggestedFilename()).toMatch(/\.pdf$/);
  await page.getByRole("link", { name: "Issue service invoice" }).click();
  await page.getByRole("button", { name: "Save changes" }).click();
  await expect(
    page.getByRole("heading", { name: "Service invoice", exact: true }),
  ).toBeVisible();
  await page.getByLabel("Amount *", { exact: true }).fill("100");
  await page.getByRole("button", { name: "Record entry" }).click();
  await expect(
    page.getByText("Billing entry recorded.", { exact: true }),
  ).toBeVisible();
  const [pdf] = await Promise.all([
    page.waitForEvent("download"),
    page.getByRole("link", { name: "Download PDF" }).click(),
  ]);
  expect(pdf.suggestedFilename()).toMatch(/\.pdf$/);
  await page.goto("/patients/");
  const [csv] = await Promise.all([
    page.waitForEvent("download"),
    page.getByRole("link", { name: "Export CSV", exact: true }).click(),
  ]);
  expect(csv.suggestedFilename()).toMatch(/\.csv$/);
  await page.goto("/reports/");
  const [xls] = await Promise.all([
    page.waitForEvent("download"),
    page.getByRole("link", { name: "Export Excel", exact: true }).click(),
  ]);
  expect(xls.suggestedFilename()).toMatch(/\.xlsx$/);
});
test("import preview and commit retains atomic workflow", async ({ page }) => {
  await login(page);
  await page.goto("/import/services/");
  await page
    .locator("input[type=file]")
    .setInputFiles({
      name: "services.csv",
      mimeType: "text/csv",
      buffer: Buffer.from(
        `name,duration,fee,active\nBrowser service ${stamp},30,500,true\n`,
      ),
    });
  await page.getByRole("button", { name: "Preview import" }).click();
  await expect(page.getByText("Valid", { exact: true })).toBeVisible();
  await page
    .getByRole("button", { name: "Commit 1 validated records" })
    .click();
  await expect(
    page.getByText(`Browser service ${stamp}`, { exact: true }),
  ).toBeVisible();
});
test("public booking, CareBot and secure link management", async ({ page }) => {
  await page.goto("/book/vital-demo/");
  await expect(
    page.getByRole("heading", { name: "Request an appointment", exact: true }),
  ).toBeVisible();
  await page
    .getByLabel("Your message", { exact: true })
    .fill("What are your opening hours?");
  await page.getByRole("button", { name: "Send", exact: true }).click();
  await expect(page.locator(".chat-bubble.assistant")).toHaveCount(2);
  await first(page.locator('[name="branch"]'));
  await first(page.locator('[name="doctor"]'));
  await first(page.locator('[name="service"]'));
  await page
    .locator('[name="start"]')
    .fill(
      new Date(Date.now() + 9 * 86400000).toISOString().slice(0, 10) + "T11:00",
    );
  await page.getByRole("button", { name: "Find available times" }).click();
  await page.locator("#slot-results button").first().click();
  await page
    .getByLabel("Patient name *", { exact: true })
    .fill(`Public demo ${stamp}`);
  await page.getByLabel("Phone *", { exact: true }).fill("+923000000088");
  await page
    .getByLabel("The clinic may contact me about this appointment request.")
    .check();
  await page
    .getByRole("button", { name: "Submit appointment request" })
    .click();
  await expect(
    page.getByRole("heading", {
      name: "Thank you. Reception will be in touch.",
    }),
  ).toBeVisible();
  await login(page);
  await page.goto(`/appointments/${appointmentId}/`);
  await page
    .getByRole("button", { name: "Create secure patient link" })
    .click();
  const link = await page
    .getByLabel("Private link", { exact: true })
    .inputValue();
  await page.getByRole("button", { name: "Sign out", exact: true }).click();
  await page.goto(link);
  await expect(
    page.getByRole("heading", { name: "Your appointment", exact: true }),
  ).toBeVisible();
  await page.locator('[name="action"]').selectOption("cancel");
  await page
    .getByRole("button", { name: "Confirm change", exact: true })
    .click();
  await expect(
    page.getByRole("heading", { name: "Your change is saved" }),
  ).toBeVisible();
  await page.goto(link);
  await expect(
    page.getByText("This record is unavailable.", { exact: true }),
  ).toBeVisible();
});
test("cross-clinic access, role restrictions and CSRF reject hostile requests", async ({
  page,
}) => {
  await login(page, "harbour.reception");
  let r = await page.request.get(`/api/clinic/patients/${patientId}/`);
  expect(r.status()).toBe(404);
  await page.getByRole("button", { name: "Sign out", exact: true }).click();
  await login(page, "demo.reception");
  r = await page.request.get("/api/clinic/team/");
  expect(r.status()).toBe(403);
  r = await page.request.post("/api/clinic/patients/new/", {
    headers: { Origin: "http://localhost:3000" },
    form: { name: "CSRF attack" },
  });
  expect(r.status()).toBe(403);
  const token = (await page.request.get("/api/clinic/").then((r) => r.json()))
    .csrf_token;
  r = await page.request.post("/api/clinic/patients/new/", {
    headers: { Origin: "https://evil.invalid", "X-CSRFToken": token },
    form: { name: "Origin attack" },
  });
  expect(r.status()).toBe(403);
});
test("doctor can read authorised encounters and rejects a disguised upload", async ({
  page,
}) => {
  await login(page, "demo.doctor");
  await page.goto("/patients/");
  await page
    .getByRole("link", { name: "Open ↗", exact: true })
    .first()
    .click();
  await page.getByRole("link", { name: "Upload document" }).click();
  await page
    .locator("input[type=file]")
    .setInputFiles({
      name: "fake.pdf",
      mimeType: "application/pdf",
      buffer: Buffer.from("%PDF-1.7\n<script>alert(1)</script>"),
    });
  await page.getByRole("button", { name: "Save changes" }).click();
  await expect(page.getByText(/Use a valid, unencrypted PDF/)).toBeVisible();
});
test("MFA enrolment, one-time recovery login and replay rejection in browser", async ({
  page,
}) => {
  await login(page, "demo.nurse");
  await page.goto("/security/");
  await page.getByText("Manual setup key", { exact: true }).click();
  const secret = await page.locator("details code").textContent();
  const { createHmac } = await import("node:crypto");
  const alphabet = "ABCDEFGHIJKLMNOPQRSTUVWXYZ234567";
  let bits = "";
  for (const ch of secret)
    bits += alphabet.indexOf(ch).toString(2).padStart(5, "0");
  const key = Buffer.from(bits.match(/.{8}/g).map((b) => parseInt(b, 2)));
  const counter = Buffer.alloc(8);
  counter.writeBigUInt64BE(BigInt(Math.floor(Date.now() / 30000)));
  const hash = createHmac("sha1", key).update(counter).digest();
  const offset = hash[19] & 15;
  const code = ((hash.readUInt32BE(offset) & 0x7fffffff) % 1000000)
    .toString()
    .padStart(6, "0");
  await page.getByLabel("Authenticator code", { exact: true }).fill(code);
  await page
    .getByLabel("Current password", { exact: true })
    .fill(credentials["demo.nurse"]);
  await page.getByRole("button", { name: "Enable verification" }).click();
  await expect(
    page.getByText("Two-step verification is enabled for your account.", {
      exact: true,
    }),
  ).toBeVisible();
  const recovery = await page.locator(".code-list code").first().textContent();
  await page.getByRole("button", { name: "Sign out", exact: true }).click();
  await page.getByLabel("Username", { exact: true }).fill("demo.nurse");
  await page
    .getByLabel("Password", { exact: true })
    .fill(credentials["demo.nurse"]);
  await page.getByRole("button", { name: "Sign in securely" }).click();
  await expect(
    page.getByRole("heading", { name: "Verify it's you" }),
  ).toBeVisible();
  await page.getByLabel("Verification code", { exact: true }).fill(recovery);
  await page.getByRole("button", { name: "Verify and sign in" }).click();
  await expect(
    page.getByRole("heading", { name: "Clinic overview", exact: true }),
  ).toBeVisible();
  await page.getByRole("button", { name: "Sign out", exact: true }).click();
  await page.getByLabel("Username", { exact: true }).fill("demo.nurse");
  await page
    .getByLabel("Password", { exact: true })
    .fill(credentials["demo.nurse"]);
  await page.getByRole("button", { name: "Sign in securely" }).click();
  await page.getByLabel("Verification code", { exact: true }).fill(recovery);
  await page.getByRole("button", { name: "Verify and sign in" }).click();
  await expect(
    page.getByText(
      "Code could not be verified. Check your authenticator or recovery code.",
      { exact: true },
    ),
  ).toBeVisible();
});
