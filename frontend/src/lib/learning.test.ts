import { describe, expect, it } from "vitest";
import { costLabel, minutesLabel, moveId, studyDaysLabel } from "./learning";

describe("learning helpers", () => {
  it("never calls something free unless it was verified", () => {
    expect(costLabel("free", null)).toEqual({ label: "Free (unverified)", verified: false });
    expect(costLabel("unknown", "2026-11-29T00:00:00Z").label).toBe("Cost not checked");
    const v = costLabel("free", "2026-11-29T00:00:00Z");
    expect(v.verified).toBe(true);
    expect(v.label).toMatch(/^Free · checked /);
  });

  it("formats minutes", () => {
    expect(minutesLabel(0)).toBe("0m");
    expect(minutesLabel(45)).toBe("45m");
    expect(minutesLabel(60)).toBe("1h");
    expect(minutesLabel(135)).toBe("2h 15m");
  });

  it("moves ids within bounds only", () => {
    expect(moveId(["a", "b", "c"], "b", -1)).toEqual(["b", "a", "c"]);
    expect(moveId(["a", "b", "c"], "c", 1)).toBeNull();
    expect(moveId(["a"], "x", 1)).toBeNull();
  });

  it("labels study days", () => {
    expect(studyDaysLabel([5, 1, 2, 3, 4])).toBe("Weekdays");
    expect(studyDaysLabel([6, 7])).toBe("Weekends");
    expect(studyDaysLabel([1, 3])).toBe("Mon, Wed");
  });
});
