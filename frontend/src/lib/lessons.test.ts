import { describe, expect, it } from "vitest";
import { buildLessonIndex, findLessonSlug, isAnswerText, lessonSections, sectionId } from "./lessons";

const LESSONS = [
  { slug: "dns", title: "DNS", summary: "", minutes: 60, matches: ["DNS", "Networking and DNS"] },
  { slug: "linux-systemd", title: "systemd", summary: "", minutes: 60, matches: ["Processes, systemd and logs", "systemd"] },
];

describe("lesson matching", () => {
  const index = buildLessonIndex(LESSONS);

  it("matches module titles case-insensitively and ignores extra spaces", () => {
    expect(findLessonSlug(index, "  networking   AND dns ")).toBe("dns");
  });

  it("falls back to the module topic", () => {
    expect(findLessonSlug(index, "My own module", "systemd")).toBe("linux-systemd");
  });

  it("returns null when nothing matches", () => {
    expect(findLessonSlug(index, "Kubernetes", null)).toBeNull();
    expect(findLessonSlug(buildLessonIndex(undefined), "DNS")).toBeNull();
  });
});

describe("lesson helpers", () => {
  it("lists sections and builds stable ids", () => {
    const body = "intro\n## Why it matters\ntext\n## Self-check quiz\n### not this\n";
    expect(lessonSections(body)).toEqual(["Why it matters", "Self-check quiz"]);
    expect(sectionId("HTTP/HTTPS and TLS")).toBe("http-https-and-tls");
  });

  it("recognises answer blocks", () => {
    expect(isAnswerText("Answer: because")).toBe(true);
    expect(isAnswerText("Note: not an answer")).toBe(false);
  });
});
