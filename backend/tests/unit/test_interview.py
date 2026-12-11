"""Pure interview rules and catalogue integrity (Step 6)."""

from __future__ import annotations

import random
from collections import Counter
from datetime import UTC, datetime, timedelta

import pytest

from app.content.interview_questions import CATEGORY_ORDER, QUESTIONS
from app.content.resources import CATALOG as RESOURCES
from app.content.resources import VERIFIED_ON
from app.core import interview as iv

T0 = datetime(2026, 11, 29, 10, 0, tzinfo=UTC)


# ------------------------------------------------------------------ catalogue
def test_catalogue_is_valid():
    assert iv.validate_catalog(QUESTIONS, known_refs=[r["url"] for r in RESOURCES]) == []


def test_catalogue_covers_every_featured_category_and_type():
    cats = Counter(q["category"] for q in QUESTIONS)
    assert set(cats) == set(CATEGORY_ORDER)
    assert all(n >= 10 for n in cats.values())
    types = {q["question_type"] for q in QUESTIONS}
    assert {"conceptual", "practical", "scenario", "behavioural"} <= types
    assert sum(1 for q in QUESTIONS if q["choices"]) >= 40  # enough for quizzes


def test_featured_topics_present():
    topics = {q["topic"] for q in QUESTIONS}
    for t in ("AWS", "Azure", "Terraform", "Docker", "Kubernetes", "CI/CD", "Linux administration", "DNS", "DNS troubleshooting",
              "CDN architecture", "Akamai fundamentals", "Caching", "SSL/TLS", "Load balancing", "WAF", "DDoS protection",
              "Zero-trust architecture", "Incident response", "Java", "Spring Boot", "Python", "PostgreSQL", "System design", "Git",
              "Behavioural interviews", "Troubleshooting scenarios"):
        assert t in topics, t


def test_references_are_only_marked_checked_when_from_verified_catalogue():
    verified = {r["url"] for r in RESOURCES}
    for q in QUESTIONS:
        if q["reference_url"]:
            assert q["reference_url"] in verified
            assert q["reference_checked_on"] == VERIFIED_ON
        else:
            assert q["reference_checked_on"] is None


def test_mock_types_each_have_questions():
    for mock in iv.MOCK_TYPE_RULES:
        n = sum(1 for q in QUESTIONS if iv.question_matches_mock(mock, q["category"], q["topic"], q["question_type"]))
        assert n >= 5, mock


def test_validate_catalog_catches_problems():
    good = dict(QUESTIONS[0])
    bad = [
        {**good, "key": "a", "choices": ["x", "y"], "correct_choice": 2},
        {**good, "key": "b", "choices": ["x"], "correct_choice": 0},
        {**good, "key": "c", "choices": None, "correct_choice": None, "question_type": "multiple_choice"},
        {**good, "key": "d", "difficulty": "expert"},
        {**good, "key": "e", "reference_url": "javascript:alert(1)"},
        {**good, "key": "f", "reference_url": None, "reference_checked_on": "2026-11-29"},
        {**good, "key": "g", "choices": ["Same", "same"], "correct_choice": 0},
        {**good, "key": "g"},
    ]
    errors = iv.validate_catalog(bad)
    for k in "abcdefg":
        assert any(e.startswith(f"{k}:") for e in errors), k
    assert any("duplicate key" in e for e in errors)


def test_catalog_version_changes_with_content():
    v1 = iv.catalog_version(QUESTIONS)
    assert v1 == iv.catalog_version(QUESTIONS)
    changed = [dict(q) for q in QUESTIONS]
    changed[0]["expected_answer"] += " (edited)"
    assert iv.catalog_version(changed) != v1


# ------------------------------------------------------------------ options & scoring
def test_shuffle_maps_back_to_original():
    rng = random.Random(7)
    choices = ["a", "b", "c", "d"]
    order = iv.shuffled_order(4, rng)
    assert sorted(order) == [0, 1, 2, 3]
    shown = iv.display_choices(choices, order)
    for display_index, text in enumerate(shown):
        original = iv.to_original(order, display_index)
        assert choices[original] == text
        assert iv.to_display(order, original) == display_index


def test_shuffle_spreads_correct_position():
    """The correct option (original index 1) should land in every display position over many attempts."""
    rng = random.Random(1)
    positions = Counter(iv.to_display(iv.shuffled_order(4, rng), 1) for _ in range(400))
    assert set(positions) == {0, 1, 2, 3}
    assert min(positions.values()) > 60


@pytest.mark.parametrize("bad", [-1, 4, 99])
def test_to_original_rejects_out_of_range(bad):
    with pytest.raises(ValueError):
        iv.to_original([2, 0, 1, 3], bad)


def test_scoring_counts_unanswered_as_incorrect():
    assert iv.is_correct(2, 2) is True
    assert iv.is_correct(1, 2) is False
    assert iv.is_correct(None, 2) is False
    assert iv.score([True, False, True, False]) == (2, 4)
    assert iv.percentage(2, 4) == 50.0
    assert iv.percentage(0, 0) is None


# ------------------------------------------------------------------ timing
def test_deadline_and_grace():
    deadline = iv.deadline_for(T0, 600)
    assert deadline == T0 + timedelta(minutes=10)
    assert iv.accepts_answers(deadline, deadline)
    assert iv.accepts_answers(deadline + timedelta(seconds=iv.GRACE_SECONDS), deadline)
    assert not iv.accepts_answers(deadline + timedelta(seconds=iv.GRACE_SECONDS + 1), deadline)
    assert iv.accepts_answers(T0 + timedelta(days=3), None)  # untimed sessions never expire
    assert iv.remaining_seconds(T0, deadline) == 600
    assert iv.remaining_seconds(deadline + timedelta(seconds=5), deadline) == 0
    assert iv.remaining_seconds(T0, None) is None


# ------------------------------------------------------------------ weak topics
def test_never_labels_topic_from_tiny_samples():
    for n in range(iv.MIN_ATTEMPTS):
        status, reason = iv.classify(n, 0, n, 0)
        assert status == "insufficient_data"
        assert "more needed" in reason


@pytest.mark.parametrize(("attempted", "correct", "expected"), [
    (5, 2, "weak"),           # 40%
    (10, 5, "weak"),          # 50%
    (10, 7, "needs_revision"),  # 70%
    (10, 8, "strong"),        # 80%
    (20, 15, "developing"),   # 75%
])
def test_classify_thresholds(attempted, correct, expected):
    status, _ = iv.classify(attempted, correct, 0, 0)
    assert status == expected


def test_recent_drop_flags_revision():
    # 30 answers at 83% overall, but the last 10 only 50%
    assert iv.classify(30, 25, 10, 5)[0] == "needs_revision"
    # a recent window smaller than MIN_ATTEMPTS is ignored
    assert iv.classify(30, 25, 4, 0)[0] == "strong"


def test_topic_stats_aggregates_and_orders():
    rows = []
    for i in range(6):  # DNS: 1/6 correct → weak
        rows.append(("Networking & CDN", "DNS", i == 0, T0 + timedelta(minutes=i)))
    for i in range(12):  # Git: 11/12 → strong
        rows.append(("Software Engineering", "Git", i != 3, T0 + timedelta(minutes=i)))
    rows.append(("Security", "WAF", True, T0))  # one answer → insufficient
    stats = iv.topic_stats(rows)
    assert [s.topic for s in stats] == ["DNS", "WAF", "Git"]
    dns, waf, git = stats
    assert (dns.attempted, dns.correct, dns.status) == (6, 1, "weak")
    assert dns.last_practiced_at == T0 + timedelta(minutes=5)
    assert waf.status == "insufficient_data"
    assert git.recent_attempted == iv.RECENT_WINDOW
    assert git.status == "strong"
