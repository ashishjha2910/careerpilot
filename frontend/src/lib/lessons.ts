import type { LessonSummary } from "@/services/lessonsApi";

export function normaliseLessonKey(text: string | null | undefined): string {
  return (text ?? "").trim().toLowerCase().replace(/\s+/g, " ");
}

/** Lower-cased roadmap module title/topic -> lesson slug. Mirrors app.content.lessons.match_index on the server. */
export function buildLessonIndex(lessons: LessonSummary[] | undefined): Map<string, string> {
  const index = new Map<string, string>();
  for (const lesson of lessons ?? []) {
    for (const name of lesson.matches) index.set(normaliseLessonKey(name), lesson.slug);
  }
  return index;
}

/** The lesson for a roadmap module: match on its title first, then on its topic. */
export function findLessonSlug(index: Map<string, string>, title?: string | null, topic?: string | null): string | null {
  return index.get(normaliseLessonKey(title)) ?? index.get(normaliseLessonKey(topic)) ?? null;
}

/** Splits lesson Markdown into its "## " sections, for the table of contents. */
export function lessonSections(body: string): string[] {
  return body.split("\n").filter((line) => line.startsWith("## ")).map((line) => line.slice(3).trim());
}

export function sectionId(title: string): string {
  return title.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/(^-|-$)/g, "");
}

/** True when a blockquote's text starts with "Answer:", i.e. a quiz or interview answer to hide until revealed. */
export function isAnswerText(text: string): boolean {
  return /^\s*answer:/i.test(text);
}
