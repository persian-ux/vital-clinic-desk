import test from "node:test";
import assert from "node:assert/strict";
import { safePath, apiPath } from "../lib/api.mjs";
test("navigation stays on the application origin", () => {
  for (const path of [
    "https://evil.invalid",
    "//evil.invalid",
    "/\\evil.invalid",
    "/path\u0000",
  ])
    assert.throws(() => safePath(path));
  assert.equal(apiPath("/patients/?q=Alice"), "/api/clinic/patients/?q=Alice");
  assert.equal(
    safePath("/login/?next=%2Fpatients%2F"),
    "/login/?next=%2Fpatients%2F",
  );
});
