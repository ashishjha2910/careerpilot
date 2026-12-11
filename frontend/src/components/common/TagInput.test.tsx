import { fireEvent, render, screen } from "@testing-library/react";
import { useState } from "react";
import { describe, expect, it } from "vitest";
import { passwordProblems } from "@/pages/LoginPage";
import { toPayload, type FieldDef } from "@/pages/profile/sections";
import { TagInput } from "./TagInput";

function Harness({ initial = [] as string[] }) {
  const [v, setV] = useState(initial);
  return <><TagInput id="t" value={v} onChange={setV} placeholder="Add" /><output data-testid="out">{v.join("|")}</output></>;
}

describe("TagInput", () => {
  it("adds on Enter, ignores case-insensitive duplicates, removes on Backspace", () => {
    render(<Harness />);
    const input = screen.getByPlaceholderText("Add");
    fireEvent.change(input, { target: { value: "Noida" } });
    fireEvent.keyDown(input, { key: "Enter" });
    fireEvent.change(input, { target: { value: "noida" } });
    fireEvent.keyDown(input, { key: "Enter" });
    fireEvent.change(input, { target: { value: "Remote" } });
    fireEvent.keyDown(input, { key: "," });
    expect(screen.getByTestId("out").textContent).toBe("Noida|Remote");
    fireEvent.keyDown(input, { key: "Backspace" });
    expect(screen.getByTestId("out").textContent).toBe("Noida");
  });
});

describe("form helpers", () => {
  it("turns blank optional fields into null", () => {
    const fields: FieldDef[] = [
      { name: "name", label: "Name", type: "text" },
      { name: "url", label: "URL", type: "url" },
      { name: "tags", label: "Tags", type: "tags" },
      { name: "current", label: "Current", type: "checkbox" },
    ];
    expect(toPayload(fields, { name: "  X ", url: "  ", tags: ["a"], current: true })).toEqual({ name: "X", url: null, tags: ["a"], current: true });
  });

  it("mirrors the backend password policy", () => {
    expect(passwordProblems("short")).toHaveLength(2);
    expect(passwordProblems("alllowercaseletters")).toHaveLength(1);
    expect(passwordProblems("Job-Pilot-2026")).toHaveLength(0);
  });
});
