import { describe, expect, it } from "vitest";
import {
  apiFieldErrors, certificationToInput, emptyCertification, emptyProject, expiryText, isSafeUrl, projectToInput, todayIso,
  validateCertification, validateProject,
} from "./portfolio";
import type { Certification, Project } from "@/services/portfolioTypes";

const TODAY = "2026-11-29";

describe("isSafeUrl", () => {
  it("accepts http(s) links only", () => {
    expect(isSafeUrl("https://github.com/me/repo")).toBe(true);
    expect(isSafeUrl("http://example.com")).toBe(true);
    expect(isSafeUrl("javascript:alert(1)")).toBe(false);
    expect(isSafeUrl("file:///etc/passwd")).toBe(false);
    expect(isSafeUrl("data:text/html,hi")).toBe(false);
    expect(isSafeUrl("github.com/me")).toBe(false);
    expect(isSafeUrl("https://")).toBe(false);
  });
});

describe("todayIso", () => {
  it("formats a local calendar date", () => {
    expect(todayIso(new Date(2026, 0, 5, 23, 59))).toBe("2026-01-05");
  });
});

describe("validateProject", () => {
  it("requires a name", () => {
    expect(validateProject(emptyProject(), TODAY).name).toMatch(/required/);
  });

  it("rejects unsafe or partial URLs on every link field", () => {
    const e = validateProject({ ...emptyProject(), name: "X", repository_url: "javascript:alert(1)", demo_url: "file:///x", documentation_url: "ftp://x" }, TODAY);
    expect(Object.keys(e).sort()).toEqual(["demo_url", "documentation_url", "repository_url"]);
  });

  it("checks date order, planning and future dates", () => {
    const base = { ...emptyProject(), name: "X", status: "completed" as const };
    expect(validateProject({ ...base, start_date: "2026-05-01", completion_date: "2026-04-01" }, TODAY).completion_date).toMatch(/on or after/);
    expect(validateProject({ ...base, status: "planning", completion_date: "2026-04-01" }, TODAY).completion_date).toMatch(/planning/);
    expect(validateProject({ ...base, completion_date: "2026-12-30" }, TODAY).completion_date).toMatch(/future/);
    expect(validateProject({ ...base, status: "in_progress", start_date: "2026-12-30" }, TODAY).start_date).toMatch(/future/);
    expect(validateProject({ ...base, status: "planning", start_date: "2026-12-30" }, TODAY)).toEqual({});
    expect(validateProject({ ...base, start_date: "2026-01-01", completion_date: TODAY }, TODAY)).toEqual({});
  });
});

describe("validateCertification", () => {
  it("validates name, URL and dates", () => {
    expect(validateCertification(emptyCertification(), TODAY).name).toBeDefined();
    const e = validateCertification({ ...emptyCertification(), name: "CCNA", credential_url: "javascript:x", issue_date: "2026-12-31" }, TODAY);
    expect(e.credential_url).toBeDefined();
    expect(e.issue_date).toMatch(/future/);
    expect(validateCertification({ ...emptyCertification(), name: "CCNA", issue_date: "2026-01-10", expiry_date: "2026-01-01" }, TODAY).expiry_date).toMatch(/after/);
    expect(validateCertification({ ...emptyCertification(), name: "CCNA", issue_date: "2026-01-10", expiry_date: "2029-01-10" }, TODAY)).toEqual({});
  });
});

describe("expiryText", () => {
  it("describes expiry in days", () => {
    expect(expiryText({ status: "no_expiry", days_until_expiry: null })).toBe("Doesn't expire");
    expect(expiryText({ status: "expired", days_until_expiry: -1 })).toBe("Expired 1 day ago");
    expect(expiryText({ status: "expiring_soon", days_until_expiry: 0 })).toBe("Expires today");
    expect(expiryText({ status: "active", days_until_expiry: 120 })).toBe("Expires in 120 days");
  });
});

describe("apiFieldErrors", () => {
  it("maps nested paths to top-level fields and keeps model-level errors general", () => {
    const r = apiFieldErrors([
      { field: "technologies.0", message: "Value error, too long" },
      { field: "demo_url", message: "Use http or https" },
      { field: "", message: "Value error, Completion date must be on or after the start date." },
    ]);
    expect(r.fields).toEqual({ technologies: "too long", demo_url: "Use http or https" });
    expect(r.general).toEqual(["Completion date must be on or after the start date."]);
  });
});

describe("round trips", () => {
  it("converts API objects into form input with skill names", () => {
    const p: Project = {
      ...emptyProject(), id: "p1", name: "DNS audit", skills: [{ id: "s1", name: "DNS" }], created_at: "", updated_at: "",
    };
    expect(projectToInput(p).skills).toEqual(["DNS"]);
    expect("id" in projectToInput(p)).toBe(false);
    const c: Certification = {
      ...emptyCertification(), id: "c1", name: "CCNA", skills: [{ id: "s2", name: "Networking" }], verified_at: null, status: "no_expiry",
      days_until_expiry: null, created_at: "", updated_at: "",
    };
    const ci = certificationToInput(c);
    expect(ci.skills).toEqual(["Networking"]);
    expect("status" in ci).toBe(false);
  });
});
