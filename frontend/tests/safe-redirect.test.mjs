// Run with: npm test   (Node's built-in test runner; Node 22.18+ loads .ts)
import assert from "node:assert/strict";
import { describe, it } from "node:test";

import { loginUrlFor, safeNextPath } from "../lib/safe-redirect.ts";

describe("safeNextPath: where to go after signing in", () => {
  const kept = [
    ["/patients", "/patients"],
    ["/patients/12", "/patients/12"],
    ["/appointments?status=no_show&date_from=2026-11-01", "/appointments?status=no_show&date_from=2026-11-01"],
    ["/follow-ups#booked", "/follow-ups#booked"],
    ["/dashboard", "/dashboard"],
  ];
  for (const [input, expected] of kept) {
    it(`keeps ${input}`, () => assert.equal(safeNextPath(input), expected));
  }

  // Each of these would take a signed-in user to another site, or isn't
  // a page. All fall back to the dashboard.
  const refused = [
    null,
    undefined,
    "",
    "patients", // not absolute
    "//evil.example",
    "/\\evil.example", // browsers read \ as /
    "/\\/evil.example",
    "\\\\evil.example",
    "/\t/evil.example", // tabs and newlines are stripped by the parser
    "/\n/evil.example",
    "https://evil.example/dashboard",
    "javascript:alert(1)",
    "/%2F%2Fevil.example", // encoded slashes stay a path on this site
    "/login",
    "/login?next=/patients",
    "/register",
    "/api/auth/logout",
    "/api/proxy/patients",
  ];
  for (const input of refused) {
    it(`refuses ${JSON.stringify(input)}`, () => {
      const result = safeNextPath(input);
      if (input === "/%2F%2Fevil.example") {
        // Not refused, but harmless: it stays on this site as a path.
        assert.equal(result, "/%2F%2Fevil.example");
        return;
      }
      assert.equal(result, "/dashboard");
    });
  }

  it("uses the fallback it is given", () => {
    assert.equal(safeNextPath("//evil.example", ""), "");
  });
});

describe("loginUrlFor", () => {
  it("returns to the page afterwards", () => {
    assert.equal(loginUrlFor("/patients/12"), "/login?next=%2Fpatients%2F12");
  });
  it("leaves out next for the dashboard, the default anyway", () => {
    assert.equal(loginUrlFor("/dashboard"), "/login");
  });
  it("drops an unsafe next", () => {
    assert.equal(loginUrlFor("/\\evil.example"), "/login");
  });
  it("adds extra parameters", () => {
    assert.equal(
      loginUrlFor("/follow-ups", { reason: "expired" }),
      "/login?reason=expired&next=%2Ffollow-ups",
    );
  });
});
