import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { LessonMarkdown } from "./LessonMarkdown";

const BODY = `## Self-check quiz

**Q1. What does DNS do?**

> **Answer:** It turns names into IP addresses.

> A normal note, not an answer.

[Good link](https://example.com) and [bad link](javascript:alert(1))

<script>alert("x")</script>
`;

describe("LessonMarkdown", () => {
  it("hides answers until the reader asks for them", () => {
    render(<LessonMarkdown body={BODY} />);
    expect(screen.queryByText(/turns names into IP addresses/)).toBeNull();
    fireEvent.click(screen.getByRole("button", { name: /show answer/i }));
    expect(screen.getByText(/turns names into IP addresses/)).toBeInTheDocument();
    expect(screen.getByText("A normal note, not an answer.")).toBeInTheDocument();
  });

  it("gives sections an anchor id", () => {
    render(<LessonMarkdown body={BODY} />);
    expect(screen.getByRole("heading", { name: "Self-check quiz" })).toHaveAttribute("id", "self-check-quiz");
  });

  it("links only to http(s) URLs and never renders raw HTML", () => {
    const { container } = render(<LessonMarkdown body={BODY} />);
    expect(screen.getByRole("link", { name: "Good link" })).toHaveAttribute("rel", "noopener noreferrer nofollow");
    expect(screen.queryByRole("link", { name: "bad link" })).toBeNull();
    expect(container.querySelector("script")).toBeNull();
  });
});
