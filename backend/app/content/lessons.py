"""Built-in study lessons: one Markdown file per topic in app/content/lessons/.

Each file starts with a small front-matter block:

    ---
    title: DNS
    summary: One sentence shown in lists.
    minutes: 45
    match: DNS | Networking and DNS
    ---

`match` lists roadmap module titles (or topics) the lesson belongs to, separated by " | " because titles can
contain commas. The body is plain Markdown with these required sections, so every lesson has the same shape:
"## Commands to try", "## Self-check quiz" and "## Interview questions". Quiz and interview answers are written
as a blockquote starting with "**Answer:**"; the web app hides them behind a "Show answer" button.

Lessons are written once, checked by hand and shipped with the app, so they work offline and cost nothing.
"""

from __future__ import annotations

import re
from functools import lru_cache
from pathlib import Path

LESSON_DIR = Path(__file__).with_name("lessons")
SLUG_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
REQUIRED_SECTIONS = ("## Commands to try", "## Self-check quiz", "## Interview questions")


class LessonFormatError(ValueError):
    pass


def _parse(path: Path) -> dict:
    text = path.read_text(encoding="utf-8").replace("\r\n", "\n")
    m = re.match(r"^---\n(.*?)\n---\n(.*)$", text, re.S)
    if not m:
        raise LessonFormatError(f"{path.name}: missing front matter")
    meta: dict[str, str] = {}
    for line in m.group(1).splitlines():
        if line.strip():
            key, sep, value = line.partition(":")
            if not sep:
                raise LessonFormatError(f"{path.name}: bad front-matter line {line!r}")
            meta[key.strip()] = value.strip()
    body = m.group(2).strip() + "\n"
    slug = path.stem
    for field in ("title", "summary", "minutes", "match"):
        if not meta.get(field):
            raise LessonFormatError(f"{path.name}: front matter needs '{field}'")
    if not SLUG_RE.match(slug):
        raise LessonFormatError(f"{path.name}: file name must be a lowercase slug")
    missing = [s for s in REQUIRED_SECTIONS if s not in body]
    if missing:
        raise LessonFormatError(f"{path.name}: missing sections {missing}")
    if "**Answer:**" not in body:
        raise LessonFormatError(f"{path.name}: quiz and interview questions need '**Answer:**' blocks")
    matches = [t.strip() for t in meta["match"].split("|") if t.strip()]
    return {
        "slug": slug,
        "title": meta["title"][:200],
        "summary": meta["summary"][:400],
        "minutes": int(meta["minutes"]),
        "matches": matches,
        "body": body,
    }


@lru_cache(maxsize=1)
def all_lessons() -> dict[str, dict]:
    lessons = {}
    for path in sorted(LESSON_DIR.glob("*.md")):
        lesson = _parse(path)
        lessons[lesson["slug"]] = lesson
    return lessons


def normalise(text: str | None) -> str:
    return re.sub(r"\s+", " ", (text or "").strip().lower())


@lru_cache(maxsize=1)
def match_index() -> dict[str, str]:
    """Lower-cased module title or topic -> lesson slug. Duplicates across lessons are a content error."""
    index: dict[str, str] = {}
    for slug, lesson in all_lessons().items():
        for name in lesson["matches"]:
            key = normalise(name)
            if key in index and index[key] != slug:
                raise LessonFormatError(f"'{name}' is matched by both {index[key]} and {slug}")
            index[key] = slug
    return index


def find_lesson(title: str | None, topic: str | None = None) -> str | None:
    index = match_index()
    return index.get(normalise(title)) or index.get(normalise(topic))


def roadmap_order() -> list[dict]:
    """Lessons in the order a learner meets them in the roadmap templates; lessons no template uses come last."""
    from app.content.roadmaps import ROADMAP_TEMPLATES

    lessons, seen, ordered = all_lessons(), set(), []
    for template in ROADMAP_TEMPLATES:
        for phase in template["phases"]:
            for module in phase["modules"]:
                slug = find_lesson(module["title"], module.get("topic"))
                if slug and slug not in seen:
                    seen.add(slug)
                    ordered.append(lessons[slug])
    ordered += [lesson for slug, lesson in lessons.items() if slug not in seen]
    return ordered
