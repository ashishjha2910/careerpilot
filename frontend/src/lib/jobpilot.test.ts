import { describe, expect, it } from "vitest";
import { importToRequest, isPortalUrl, localInputToIso, moveItem, nextActions, validateImport } from "./jobpilot";

describe("validateImport", () => {
  it("requires a safe, non-portal URL in url mode", () => {
    expect(validateImport({ mode: "url", url: "" }).url).toBeTruthy();
    expect(validateImport({ mode: "url", url: "javascript:alert(1)" }).url).toBeTruthy();
    expect(validateImport({ mode: "url", url: "https://www.linkedin.com/jobs/view/1" }).url).toMatch(/login/);
    expect(validateImport({ mode: "url", url: "https://careers.acme.com/jobs/1" })).toEqual({});
  });
  it("requires title, company and a real description in text mode", () => {
    const e = validateImport({ mode: "text", title: " ", company_name: "", description: "short" });
    expect(Object.keys(e).sort()).toEqual(["company_name", "description", "title"]);
    expect(validateImport({ mode: "text", title: "Dev", company_name: "Acme", description: "x".repeat(60) })).toEqual({});
  });
});

describe("importToRequest", () => {
  it("sends only the fields for the chosen mode, trimmed", () => {
    expect(importToRequest({ mode: "url", url: " https://a.com/j ", title: "ignored" })).toEqual({ mode: "url", url: "https://a.com/j" });
    expect(importToRequest({ mode: "text", title: " Dev ", company_name: "Acme", description: " d ", location: "" }))
      .toEqual({ mode: "text", url: null, title: "Dev", company_name: "Acme", location: null, description: "d" });
  });
});

describe("helpers", () => {
  it("detects portal hosts", () => {
    expect(isPortalUrl("https://in.indeed.com/viewjob?jk=1")).toBe(true);
    expect(isPortalUrl("https://notlinkedin.com/x")).toBe(false);
    expect(isPortalUrl("nope")).toBe(false);
  });
  it("offers approval before applying", () => {
    expect(nextActions("awaiting_approval", false)).toContain("approve");
    expect(nextActions("awaiting_approval", false)).not.toContain("applied");
    expect(nextActions("awaiting_approval", true)).toContain("applied");
    expect(nextActions("rejected", false)).toEqual([]);
  });
  it("converts local datetime input", () => {
    expect(localInputToIso("")).toBeNull();
    expect(localInputToIso("2026-12-10T09:30")).toMatch(/^2026-12-1\dT/);
  });
  it("moves items within bounds", () => {
    expect(moveItem([1, 2, 3], 0, 1)).toEqual([2, 1, 3]);
    expect(moveItem([1, 2, 3], 0, -1)).toEqual([1, 2, 3]);
  });
});
