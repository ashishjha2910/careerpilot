import { describe, expect, it } from "vitest";
import { dateRange, humanize, scoreBand, timeAgo, toNumber } from "./format";

describe("format helpers", () => {
  it("parses decimal strings from the API", () => {
    expect(toNumber("1000000.00")).toBe(1_000_000);
    expect(toNumber(null)).toBeNull();
    expect(toNumber("abc")).toBeNull();
  });

  it("bands scores with the documented thresholds", () => {
    expect(scoreBand(85)).toBe("strong");
    expect(scoreBand(84.9)).toBe("review");
    expect(scoreBand(50)).toBe("possible");
    expect(scoreBand(49)).toBe("low");
  });

  it("formats relative times", () => {
    const now = new Date("2026-01-10T12:00:00Z");
    expect(timeAgo("2026-01-10T11:59:30Z", now)).toBe("just now");
    expect(timeAgo("2026-01-09T12:00:00Z", now)).toMatch(/yesterday|1 day ago/);
    expect(timeAgo(null, now)).toBe("—");
  });

  it("formats date ranges and labels", () => {
    expect(dateRange("2024-01-15", null, true)).toMatch(/Present$/);
    expect(dateRange(null, null)).toBe("");
    expect(humanize("practical_exposure")).toBe("Practical exposure");
  });
});
