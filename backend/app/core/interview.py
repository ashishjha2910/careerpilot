"""Pure interview-practice rules (no database or framework imports, unit-tested in tests/unit/test_interview.py).

- Option shuffling: each quiz/assessment attempt gets its own option order, so the correct option's
  position carries no information. Clients only ever see display positions.
- Scoring: correctness is computed here from the stored selection and the catalogue's answer key.
  Nothing a client sends is ever treated as a score or a correctness flag.
- Timing: an assessment's deadline is fixed by the server when it starts. Answers are accepted until the
  deadline plus a small network grace; after that the session is finalised as expired.
- Weak topics: a topic needs MIN_ATTEMPTS graded answers before it is labelled at all.
"""

from __future__ import annotations

import hashlib
import json
import random
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from datetime import datetime, timedelta

from app.core.constants import DIFFICULTIES, MOCK_TYPES, QUESTION_TYPES

GRACE_SECONDS = 3          # network allowance after an assessment deadline
MIN_ATTEMPTS = 5           # graded answers needed before a topic is labelled
RECENT_WINDOW = 10         # most recent graded answers used for "recent accuracy"
WEAK_BELOW = 60.0          # accuracy (%) below this → weak
REVISE_BELOW = 75.0        # accuracy (%) below this → needs revision
STRONG_FROM = 80.0         # accuracy (%) from this → strong
RECENT_DROP_POINTS = 15.0  # recent accuracy this far below overall → needs revision

DEFAULT_COUNTS = {"flashcards": 20, "quiz": 10, "assessment": 15, "mock_interview": 5}

# Which part of the catalogue each mock-interview type draws from. Keys are categories/topics/types as
# written in content/interview_questions.py; a question matches if ANY rule matches.
MOCK_TYPE_RULES: dict[str, dict[str, tuple[str, ...]]] = {
    "technical": {"categories": ("Software Engineering",)},
    "behavioural": {"categories": ("Professional Skills",), "question_types": ("behavioural",)},
    "system_design": {"topics": ("System design", "Cloud architecture", "Backend architecture", "CDN architecture", "Origin and failover")},
    "networking_infrastructure": {"categories": ("Networking & CDN",), "topics": ("Linux administration",)},
    "security_operations": {"categories": ("Security",)},
    "cloud_devops": {"categories": ("Cloud & Infrastructure",)},
}
assert set(MOCK_TYPE_RULES) == set(MOCK_TYPES)


# ------------------------------------------------------------------ catalogue
def catalog_version(questions: Sequence[dict]) -> str:
    """Content hash of the curated catalogue; a change triggers a re-sync into the database."""
    payload = json.dumps(questions, sort_keys=True, ensure_ascii=False, default=str)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def validate_catalog(questions: Sequence[dict], known_refs: Iterable[str] = ()) -> list[str]:
    """Return a list of problems (empty = valid). Mirrors the database CHECK constraints plus content rules."""
    errors: list[str] = []
    refs = set(known_refs)
    seen: set[str] = set()
    for q in questions:
        k = q.get("key", "?")
        if k in seen:
            errors.append(f"{k}: duplicate key")
        seen.add(k)
        if not (0 < len(k) <= 80):
            errors.append(f"{k}: key length")
        for f in ("category", "topic", "question", "expected_answer", "explanation", "example"):
            if not (q.get(f) or "").strip():
                errors.append(f"{k}: missing {f}")
        if len(q.get("question", "")) > 2000:
            errors.append(f"{k}: question too long")
        if len(q.get("category", "")) > 80 or len(q.get("topic", "")) > 120:
            errors.append(f"{k}: category/topic too long")
        if q.get("difficulty") not in DIFFICULTIES:
            errors.append(f"{k}: bad difficulty")
        if q.get("question_type") not in QUESTION_TYPES:
            errors.append(f"{k}: bad question_type")
        if len(q.get("follow_ups") or []) < 1:
            errors.append(f"{k}: needs at least one follow-up")
        choices, correct = q.get("choices"), q.get("correct_choice")
        if choices is None:
            if correct is not None or q.get("choice_prompt"):
                errors.append(f"{k}: answer key or prompt without choices")
            if q.get("question_type") == "multiple_choice":
                errors.append(f"{k}: multiple_choice without choices")
        else:
            if not (2 <= len(choices) <= 6):
                errors.append(f"{k}: needs 2-6 choices")
            if len({c.strip().lower() for c in choices}) != len(choices) or any(not c.strip() for c in choices):
                errors.append(f"{k}: blank or duplicate choices")
            if not isinstance(correct, int) or not (0 <= correct < len(choices)):
                errors.append(f"{k}: correct_choice out of range")
        url, checked = q.get("reference_url"), q.get("reference_checked_on")
        if url and not url.lower().startswith(("https://", "http://")):
            errors.append(f"{k}: reference must be http(s)")
        if checked and not url:
            errors.append(f"{k}: checked date without reference")
        if url and refs and url not in refs:
            errors.append(f"{k}: reference not in the verified resource catalogue")
    return errors


def question_matches_mock(mock_type: str, category: str, topic: str, question_type: str) -> bool:
    rules = MOCK_TYPE_RULES[mock_type]
    return (category in rules.get("categories", ()) or topic in rules.get("topics", ())
            or question_type in rules.get("question_types", ()))


# ------------------------------------------------------------------ options
def shuffled_order(n: int, rng: random.Random | None = None) -> list[int]:
    """A random permutation of range(n): order[display_position] = original index."""
    order = list(range(n))
    (rng or random.SystemRandom()).shuffle(order)
    return order


def display_choices(choices: Sequence[str], order: Sequence[int] | None) -> list[str]:
    return [choices[i] for i in order] if order else list(choices)


def to_original(order: Sequence[int] | None, display_index: int) -> int:
    """Map a displayed position back to the catalogue index. Raises ValueError when out of range."""
    if not order or not (0 <= display_index < len(order)):
        raise ValueError("Choice is out of range.")
    return order[display_index]


def to_display(order: Sequence[int] | None, original_index: int | None) -> int | None:
    if original_index is None or not order:
        return original_index
    return list(order).index(original_index)


# ------------------------------------------------------------------ scoring
def is_correct(selected_original: int | None, correct_original: int | None) -> bool:
    """Unanswered counts as incorrect. Only the server's stored answer key is consulted."""
    return selected_original is not None and correct_original is not None and selected_original == correct_original


def score(results: Iterable[bool]) -> tuple[int, int]:
    rs = list(results)
    return sum(1 for r in rs if r), len(rs)


def percentage(correct: int | None, total: int | None) -> float | None:
    if correct is None or not total:
        return None
    return round(100.0 * correct / total, 1)


# ------------------------------------------------------------------ timing
def deadline_for(started_at: datetime, time_limit_seconds: int) -> datetime:
    return started_at + timedelta(seconds=time_limit_seconds)


def accepts_answers(now: datetime, deadline: datetime | None, grace_seconds: int = GRACE_SECONDS) -> bool:
    return deadline is None or now <= deadline + timedelta(seconds=grace_seconds)


def remaining_seconds(now: datetime, deadline: datetime | None) -> int | None:
    if deadline is None:
        return None
    return max(0, int((deadline - now).total_seconds()))


# ------------------------------------------------------------------ weak topics
@dataclass
class TopicStats:
    category: str
    topic: str
    attempted: int = 0
    correct: int = 0
    recent_attempted: int = 0
    recent_correct: int = 0
    last_practiced_at: datetime | None = None
    status: str = "insufficient_data"
    reason: str = ""
    _recent: list[bool] = field(default_factory=list, repr=False)

    @property
    def accuracy(self) -> float | None:
        return percentage(self.correct, self.attempted)

    @property
    def recent_accuracy(self) -> float | None:
        return percentage(self.recent_correct, self.recent_attempted)


def classify(attempted: int, correct: int, recent_attempted: int, recent_correct: int) -> tuple[str, str]:
    """Label a topic from graded answers. Never labels a topic on fewer than MIN_ATTEMPTS answers."""
    if attempted < MIN_ATTEMPTS:
        need = MIN_ATTEMPTS - attempted
        return "insufficient_data", f"{attempted} graded answer{'s' if attempted != 1 else ''} so far; {need} more needed before judging this topic."
    acc = 100.0 * correct / attempted
    recent = 100.0 * recent_correct / recent_attempted if recent_attempted >= MIN_ATTEMPTS else None
    if acc < WEAK_BELOW:
        return "weak", f"{acc:.0f}% correct over {attempted} answers (below {WEAK_BELOW:.0f}%)."
    if recent is not None and recent <= acc - RECENT_DROP_POINTS:
        return "needs_revision", f"Recent accuracy {recent:.0f}% is well below your overall {acc:.0f}%."
    if acc < REVISE_BELOW:
        return "needs_revision", f"{acc:.0f}% correct over {attempted} answers (below {REVISE_BELOW:.0f}%)."
    if acc >= STRONG_FROM:
        return "strong", f"{acc:.0f}% correct over {attempted} answers."
    return "developing", f"{acc:.0f}% correct over {attempted} answers."


def topic_stats(rows: Iterable[tuple[str, str, bool, datetime]]) -> list[TopicStats]:
    """Aggregate graded answers (category, topic, is_correct, answered_at) into per-topic stats.

    Recent accuracy uses the RECENT_WINDOW most recent answers in each topic.
    """
    by_topic: dict[tuple[str, str], TopicStats] = {}
    for category, topic, correct, at in sorted(rows, key=lambda r: r[3], reverse=True):
        st = by_topic.setdefault((category, topic), TopicStats(category, topic))
        st.attempted += 1
        st.correct += 1 if correct else 0
        if st.last_practiced_at is None:
            st.last_practiced_at = at
        if len(st._recent) < RECENT_WINDOW:
            st._recent.append(bool(correct))
    out = []
    for st in by_topic.values():
        st.recent_attempted = len(st._recent)
        st.recent_correct = sum(st._recent)
        st.status, st.reason = classify(st.attempted, st.correct, st.recent_attempted, st.recent_correct)
        out.append(st)
    order = {"weak": 0, "needs_revision": 1, "developing": 2, "insufficient_data": 3, "strong": 4}
    out.sort(key=lambda s: (order[s.status], s.accuracy if s.accuracy is not None else 101, s.category, s.topic))
    return out
