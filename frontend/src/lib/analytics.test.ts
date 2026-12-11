import { describe, expect, it } from "vitest";
import { formatMinutes, presetRange, rangeError } from "./analytics";

describe("analytics helpers", () => {
  it("builds inclusive preset ranges", () => {
    expect(presetRange(7, new Date(2026, 11, 11))).toEqual({ from: "2026-12-05", to: "2026-12-11" });
    expect(presetRange(30, new Date(2026, 0, 15))).toEqual({ from: "2025-12-17", to: "2026-01-15" });
  });
  it("validates custom ranges", () => {
    expect(rangeError("2026-12-01", "2026-12-11")).toBeNull();
    expect(rangeError("2026-12-11", "2026-12-01")).toMatch(/before/);
    expect(rangeError("2024-01-01", "2026-12-01")).toMatch(/366/);
    expect(rangeError("", "2026-12-01")).toMatch(/both/);
  });
  it("formats minutes", () => {
    expect(formatMinutes(45)).toBe("45 min");
    expect(formatMinutes(120)).toBe("2 h");
    expect(formatMinutes(135)).toBe("2 h 15 min");
  });
});
