"""Interview Preparation (Step 6): question bank, flashcards, quizzes, timed assessments, mock interviews,
practice history and weak-topic analysis.

Security rules (tested in tests/integration/test_interview.py):
- Every session, attempt and bookmark is read through the signed-in user's id (InterviewRepository).
- Answer keys (correct option, expected answer, explanation) are never serialized for a running quiz or
  assessment. Flashcards and mock interviews reveal one question at a time, on request, and a mock answer
  is locked once its expected answer is shown.
- Scores and correctness are computed here from stored selections. Request bodies can't carry them
  (StrictInput rejects unknown fields).
- Assessment deadlines come from the server clock. There is no background job: an overdue session is
  finalised as "expired" the next time it is read, answered or submitted, scoring only answers saved
  before the deadline (later answers are rejected).
- Nothing here writes to profile_skills, career goals, learning tasks or job matches. Weak-topic
  analysis only reads roadmap tasks and Learning Hub resources to suggest what to revisit.
"""

from __future__ import annotations

import uuid
from collections import Counter, defaultdict
from datetime import UTC, datetime, timedelta

from sqlalchemy import Date, case, cast, exists, func, or_, select, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session

from app.content.interview_questions import CATEGORY_ORDER, QUESTIONS
from app.core import interview as iv
from app.core.config import Settings
from app.core.errors import ConflictError, NotFoundError, ValidationFailedError
from app.database.models import (
    InterviewAttempt,
    InterviewQuestion,
    InterviewSession,
    LearningModule,
    LearningPath,
    LearningPhase,
    LearningResource,
    LearningTask,
    Skill,
    User,
    interview_bookmarks,
)
from app.repositories.interview import InterviewRepository
from app.repositories.profiles import SkillRepository
from app.schemas.interview import AnswersIn, SessionCreate
from app.services import audit

Q = InterviewQuestion
A = InterviewAttempt
S = InterviewSession

MC_KINDS = ("quiz", "assessment")
FINISHED_GRADED = ("submitted", "expired")
CATALOG_VERSION = iv.catalog_version(QUESTIONS)
_CATALOG_FIELDS = ("category", "topic", "difficulty", "question_type", "question", "expected_answer", "explanation", "example",
                   "follow_ups", "tags", "choices", "choice_prompt", "correct_choice", "reference_url", "reference_checked_on")
_DIFFICULTY_ORDER = case((Q.difficulty == "beginner", 0), (Q.difficulty == "intermediate", 1), else_=2)


def _like(q: str) -> str:
    return "%" + q.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"


def ensure_catalog(db: Session) -> bool:
    """Sync content/interview_questions.py into interview_questions (idempotent, cheap when up to date).

    Matched on catalog_key so attempt history survives edits. Entries removed from the catalogue are
    deactivated, never deleted (attempts reference them with ON DELETE RESTRICT).
    """
    total, current = db.execute(
        select(func.count(), func.count().filter(Q.catalog_version == CATALOG_VERSION)).where(Q.is_active.is_(True))
    ).one()
    if total == current == len(QUESTIONS):
        return False
    skills = SkillRepository(db)
    skill_ids = {name: skills.get_or_create(name).id for name in sorted({q["skill"] for q in QUESTIONS if q.get("skill")})}
    rows = [{
        "catalog_key": q["key"], "catalog_version": CATALOG_VERSION, "skill_id": skill_ids.get(q.get("skill")), "is_active": True,
        **{f: q.get(f) for f in _CATALOG_FIELDS},
    } for q in QUESTIONS]
    stmt = pg_insert(Q).values(rows)
    stmt = stmt.on_conflict_do_update(
        index_elements=[Q.catalog_key],
        set_={c: stmt.excluded[c] for c in ("catalog_version", "skill_id", "is_active", *_CATALOG_FIELDS)},
    )
    db.execute(stmt)
    db.execute(update(Q).where(Q.catalog_key.notin_([q["key"] for q in QUESTIONS])).values(is_active=False, catalog_version=CATALOG_VERSION))
    db.flush()
    return True


class InterviewService:
    def __init__(self, db: Session, user: User, settings: Settings):
        self.db = db
        self.user = user
        self.settings = settings
        self.repo = InterviewRepository(db, user.id)

    @staticmethod
    def now() -> datetime:
        return datetime.now(UTC)

    def _audit(self, action: str, entity_type: str, entity_id: uuid.UUID, ip: str | None, **details) -> None:
        audit.record(self.db, action, user_id=self.user.id, entity_type=entity_type, entity_id=entity_id, ip_address=ip,
                     details=details or None)

    # ================================================================ question bank
    def _user_stats(self):
        """Per-question practice stats for this user: attempts, last practised, last self-rating, bookmark."""
        signal = or_(A.answered_at.isnot(None), A.self_rating.isnot(None), A.revealed_at.isnot(None))
        practiced = func.coalesce(A.answered_at, A.revealed_at)
        stats = (select(A.question_id.label("qid"), func.count().label("attempts"), func.max(practiced).label("last_at"))
                 .join(S, S.id == A.session_id).where(S.user_id == self.user.id, signal).group_by(A.question_id).subquery())
        rating = (select(A.question_id.label("qid"), A.self_rating.label("rating"))
                  .join(S, S.id == A.session_id).where(S.user_id == self.user.id, A.self_rating.isnot(None))
                  .order_by(A.question_id, A.updated_at.desc()).distinct(A.question_id).subquery())
        bookmarked = exists().where(interview_bookmarks.c.user_id == self.user.id, interview_bookmarks.c.question_id == Q.id)
        return stats, rating, bookmarked

    def _question_item(self, q: Q, attempts, last_at, rating, bookmarked) -> dict:
        return {
            "id": q.id, "category": q.category, "topic": q.topic, "difficulty": q.difficulty, "question_type": q.question_type,
            "question": q.question, "tags": q.tags, "has_choices": q.choices is not None, "has_reference": q.reference_url is not None,
            "bookmarked": bool(bookmarked), "attempts": attempts or 0, "last_practiced_at": last_at, "last_self_rating": rating,
            "created_at": q.created_at,
        }

    def list_questions(self, *, q: str | None = None, category: str | None = None, topic: str | None = None,
                       difficulty: str | None = None, question_type: str | None = None, has_choices: bool | None = None,
                       bookmarked: bool | None = None, attempted: bool | None = None, sort: str = "recommended",
                       limit: int = 20, offset: int = 0) -> dict:
        ensure_catalog(self.db)
        stats, rating, is_bookmarked = self._user_stats()
        stmt = (select(Q, stats.c.attempts, stats.c.last_at, rating.c.rating, is_bookmarked.label("bookmarked"))
                .outerjoin(stats, stats.c.qid == Q.id).outerjoin(rating, rating.c.qid == Q.id).where(Q.is_active.is_(True)))
        if q:
            pattern = _like(q)
            stmt = stmt.where(or_(Q.question.ilike(pattern, escape="\\"), Q.topic.ilike(pattern, escape="\\"),
                                  Q.category.ilike(pattern, escape="\\"),
                                  func.array_to_string(Q.tags, " ").ilike(pattern, escape="\\")))
        if category:
            stmt = stmt.where(Q.category == category)
        if topic:
            stmt = stmt.where(Q.topic == topic)
        if difficulty:
            stmt = stmt.where(Q.difficulty == difficulty)
        if question_type:
            stmt = stmt.where(Q.question_type == question_type)
        if has_choices is not None:
            stmt = stmt.where(Q.choices.isnot(None) if has_choices else Q.choices.is_(None))
        if bookmarked is not None:
            stmt = stmt.where(is_bookmarked if bookmarked else ~is_bookmarked)
        if attempted is not None:
            stmt = stmt.where(stats.c.attempts.isnot(None) if attempted else stats.c.attempts.is_(None))
        total = self.db.scalar(select(func.count()).select_from(stmt.order_by(None).subquery()))
        category_rank = case({c: i for i, c in enumerate(CATEGORY_ORDER)}, value=Q.category, else_=len(CATEGORY_ORDER))
        order = {
            "recommended": (category_rank, Q.topic, _DIFFICULTY_ORDER, Q.catalog_key),
            "difficulty": (_DIFFICULTY_ORDER, category_rank, Q.topic, Q.catalog_key),
            "difficulty_desc": (_DIFFICULTY_ORDER.desc(), category_rank, Q.topic, Q.catalog_key),
            "recent": (Q.created_at.desc(), Q.catalog_key),
        }[sort]
        rows = self.db.execute(stmt.order_by(*order).limit(limit).offset(offset)).all()
        return {"items": [self._question_item(*r) for r in rows], "total": total, "limit": limit, "offset": offset}

    def get_question(self, question_id: uuid.UUID) -> dict:
        ensure_catalog(self.db)
        stats, rating, is_bookmarked = self._user_stats()
        row = self.db.execute(
            select(Q, stats.c.attempts, stats.c.last_at, rating.c.rating, is_bookmarked.label("bookmarked"))
            .outerjoin(stats, stats.c.qid == Q.id).outerjoin(rating, rating.c.qid == Q.id)
            .where(Q.id == question_id, Q.is_active.is_(True))
        ).first()
        if row is None:
            raise NotFoundError("Question not found.")
        q = row[0]
        graded, correct = self.db.execute(
            select(func.count(), func.count().filter(A.is_correct.is_(True))).join(S, S.id == A.session_id)
            .where(S.user_id == self.user.id, A.question_id == q.id, A.is_correct.isnot(None))
        ).one()
        # Deliberately excludes the multiple-choice options and answer key: the bank is for study,
        # quizzes are for testing, and a quiz's options are only ever served by the session API.
        return {
            **self._question_item(*row),
            "expected_answer": q.expected_answer, "explanation": q.explanation, "example": q.example, "follow_ups": q.follow_ups,
            "reference_url": q.reference_url, "reference_checked_on": q.reference_checked_on,
            "skill": {"id": q.skill.id, "name": q.skill.name} if q.skill else None,
            "graded_attempts": graded, "graded_correct": correct,
        }

    def topics(self) -> dict:
        ensure_catalog(self.db)
        rows = self.db.execute(
            select(Q.category, Q.topic, func.count(), func.count().filter(Q.choices.isnot(None)))
            .where(Q.is_active.is_(True)).group_by(Q.category, Q.topic)
        ).all()
        by_cat: dict[str, list[dict]] = defaultdict(list)
        for category, topic, n, mc in rows:
            by_cat[category].append({"topic": topic, "questions": n, "multiple_choice": mc})
        rank = {c: i for i, c in enumerate(CATEGORY_ORDER)}
        cats = []
        for category in sorted(by_cat, key=lambda c: (rank.get(c, len(rank)), c)):
            topics = sorted(by_cat[category], key=lambda t: t["topic"].lower())
            cats.append({"category": category, "questions": sum(t["questions"] for t in topics),
                         "multiple_choice": sum(t["multiple_choice"] for t in topics), "topics": topics})
        return {"categories": cats, "total_questions": sum(c["questions"] for c in cats),
                "total_multiple_choice": sum(c["multiple_choice"] for c in cats)}

    def set_bookmark(self, question_id: uuid.UUID, on: bool, ip: str | None) -> dict:
        ensure_catalog(self.db)
        if self.repo.active_question(question_id) is None:
            raise NotFoundError("Question not found.")
        if on:
            self.db.execute(pg_insert(interview_bookmarks).values(user_id=self.user.id, question_id=question_id)
                            .on_conflict_do_nothing())
        else:
            self.db.execute(interview_bookmarks.delete().where(interview_bookmarks.c.user_id == self.user.id,
                                                               interview_bookmarks.c.question_id == question_id))
        self._audit("interview.bookmark_add" if on else "interview.bookmark_remove", "interview_question", question_id, ip)
        return {"question_id": question_id, "bookmarked": on}

    # ================================================================ sessions
    def _latest_signal(self):
        """Most recent practice signal per question for this user (used by the 'needs practice' pool)."""
        return (select(A.question_id.label("qid"), A.self_rating.label("rating"), A.is_correct.label("correct"))
                .join(S, S.id == A.session_id)
                .where(S.user_id == self.user.id, or_(A.is_correct.isnot(None), A.self_rating.isnot(None)))
                .order_by(A.question_id, func.coalesce(S.finished_at, A.answered_at, A.updated_at).desc())
                .distinct(A.question_id).subquery())

    def create_session(self, data: SessionCreate, ip: str | None) -> InterviewSession:
        ensure_catalog(self.db)
        count = data.question_count or iv.DEFAULT_COUNTS[data.kind]
        stmt = select(Q).where(Q.is_active.is_(True))
        if data.kind in MC_KINDS:
            stmt = stmt.where(Q.choices.isnot(None))
        if data.mock_type:
            rules = iv.MOCK_TYPE_RULES[data.mock_type]
            stmt = stmt.where(or_(Q.category.in_(rules.get("categories", ())), Q.topic.in_(rules.get("topics", ())),
                                  Q.question_type.in_(rules.get("question_types", ()))))
        if data.categories:
            stmt = stmt.where(Q.category.in_(data.categories))
        if data.topics:
            stmt = stmt.where(Q.topic.in_(data.topics))
        if data.difficulty:
            stmt = stmt.where(Q.difficulty == data.difficulty)
        if data.pool == "bookmarked":
            stmt = stmt.where(exists().where(interview_bookmarks.c.user_id == self.user.id, interview_bookmarks.c.question_id == Q.id))
        elif data.pool == "needs_practice":
            latest = self._latest_signal()
            stmt = stmt.join(latest, latest.c.qid == Q.id).where(or_(latest.c.rating.in_(("needs_practice", "partial")),
                                                                    latest.c.correct.is_(False)))
        elif data.pool == "unattempted":
            stmt = stmt.where(~exists().where(A.question_id == Q.id, A.session_id == S.id, S.user_id == self.user.id,
                                              or_(A.answered_at.isnot(None), A.self_rating.isnot(None))))
        questions = list(self.db.scalars(stmt.order_by(func.random()).limit(count)))
        if not questions:
            raise ValidationFailedError("No questions match these settings. Try fewer filters, another difficulty or the full question pool.")

        now = self.now()
        limit_s = data.time_limit_minutes * 60 if data.time_limit_minutes else None
        s = InterviewSession(
            user_id=self.user.id, kind=data.kind, mock_type=data.mock_type, status="in_progress", difficulty=data.difficulty,
            filters={"categories": data.categories, "topics": data.topics, "pool": data.pool, "requested_count": count},
            question_count=len(questions), time_limit_seconds=limit_s, started_at=now,
            deadline_at=iv.deadline_for(now, limit_s) if limit_s else None,
        )
        s.attempts = [
            InterviewAttempt(question_id=q.id, position=i,
                             choice_order=iv.shuffled_order(len(q.choices)) if data.kind in MC_KINDS else None)
            for i, q in enumerate(questions)
        ]
        self.db.add(s)
        self.db.flush()
        self._audit("interview.session_start", "interview_session", s.id, ip, kind=s.kind, questions=s.question_count)
        return s

    def _owned(self, session_id: uuid.UUID, *, for_update: bool = False) -> InterviewSession:
        s = self.repo.session(session_id, for_update=for_update)
        if s is None:
            raise NotFoundError("Practice session not found.")
        return s

    def _finalize(self, s: InterviewSession, status: str, finished_at: datetime, ip: str | None = None) -> None:
        if s.kind in MC_KINDS and status in FINISHED_GRADED:
            results = []
            for a in s.attempts:
                a.is_correct = iv.is_correct(a.selected_choice, a.question.correct_choice)
                results.append(a.is_correct)
            s.score_correct, s.score_total = iv.score(results)
        s.status = status
        s.finished_at = finished_at
        action = {"submitted": "interview.session_submit", "expired": "interview.session_expire", "abandoned": "interview.session_abandon"}[status]
        details = {"kind": s.kind}
        if s.score_total is not None:
            details |= {"score": s.score_correct, "total": s.score_total}
        self._audit(action, "interview_session", s.id, ip, **details)

    def _expire_if_due(self, s: InterviewSession, now: datetime) -> bool:
        if s.status == "in_progress" and s.deadline_at is not None and not iv.accepts_answers(now, s.deadline_at):
            self._finalize(s, "expired", s.deadline_at)
            return True
        return False

    def expire_overdue(self) -> int:
        """Finalise this user's overdue assessments (called before listing; no background job needed)."""
        cutoff = self.now() - timedelta(seconds=iv.GRACE_SECONDS)
        overdue = self.db.scalars(self.repo.sessions_query().where(S.status == "in_progress", S.deadline_at.isnot(None),
                                                                   S.deadline_at < cutoff).with_for_update())
        n = 0
        for s in overdue:
            self._finalize(s, "expired", s.deadline_at)
            n += 1
        return n

    def get_session(self, session_id: uuid.UUID) -> InterviewSession:
        s = self._owned(session_id, for_update=True)
        self._expire_if_due(s, self.now())
        return s

    def _require_running(self, s: InterviewSession) -> datetime:
        now = self.now()
        if self._expire_if_due(s, now):
            # Persist the expiry before rejecting the late request.
            self.db.commit()
            raise ConflictError("Time is up. The assessment was submitted automatically with the answers saved before the deadline.",
                                details=[{"field": "session", "message": "expired"}])
        if s.status != "in_progress":
            raise ConflictError("This practice session is already finished.")
        return now

    def save_answers(self, session_id: uuid.UUID, data: AnswersIn) -> InterviewSession:
        s = self._owned(session_id, for_update=True)
        now = self._require_running(s)
        by_question = {a.question_id: a for a in s.attempts}
        for ans in data.answers:
            a = by_question.get(ans.question_id)
            if a is None:
                raise NotFoundError("That question isn't part of this session.")
            if s.kind in MC_KINDS:
                if ans.answer_text is not None or ans.self_rating is not None:
                    raise ValidationFailedError("Only an option can be chosen in a quiz or assessment.")
                if ans.choice is None:
                    a.selected_choice, a.answered_at = None, None
                else:
                    try:
                        a.selected_choice = iv.to_original(a.choice_order, ans.choice)
                    except ValueError:
                        raise ValidationFailedError("That option doesn't exist for this question.") from None
                    a.answered_at = now
            elif s.kind == "flashcards":
                if ans.choice is not None or ans.answer_text is not None:
                    raise ValidationFailedError("Flashcards are only marked Known or Needs practice.")
                if ans.self_rating not in ("known", "needs_practice"):
                    raise ValidationFailedError("Mark the card as Known or Needs practice.")
                if a.revealed_at is None:
                    raise ConflictError("Reveal the answer before marking the card.")
                a.self_rating, a.answered_at = ans.self_rating, now
            else:  # mock interview
                if ans.choice is not None:
                    raise ValidationFailedError("Mock interview answers are written, not multiple choice.")
                if ans.answer_text is None and ans.self_rating is None:
                    raise ValidationFailedError("Nothing to save.")
                if ans.answer_text is not None:
                    if a.revealed_at is not None:
                        raise ConflictError("Your answer is locked once the expected answer has been shown.")
                    a.answer_text = ans.answer_text.strip() or None
                    a.answered_at = now if a.answer_text else None
                if ans.self_rating is not None:
                    if a.revealed_at is None:
                        raise ConflictError("Rate your answer after revealing the expected answer.")
                    a.self_rating = ans.self_rating
        self.db.flush()
        return s

    def attempt_for_feedback(self, session_id: uuid.UUID, question_id: uuid.UUID) -> InterviewAttempt:
        """The mock-interview answer the learner wants AI feedback on. Only after they wrote it and saw the reference,
        so the AI never answers the question for them."""
        s = self._owned(session_id)
        if s.kind != "mock_interview":
            raise ConflictError("AI feedback is only available for mock interview answers.")
        a = next((x for x in s.attempts if x.question_id == question_id), None)
        if a is None:
            raise NotFoundError("That question isn't part of this session.")
        if not (a.answer_text or "").strip():
            raise ValidationFailedError("Write and save your answer first.")
        if a.revealed_at is None:
            raise ConflictError("Reveal the expected answer first, then ask for feedback.")
        return a

    def reveal(self, session_id: uuid.UUID, question_id: uuid.UUID, skip: bool) -> InterviewSession:
        s = self._owned(session_id, for_update=True)
        now = self._require_running(s)
        if s.kind in MC_KINDS:
            raise ConflictError("Answers are shown after you submit.")
        a = next((x for x in s.attempts if x.question_id == question_id), None)
        if a is None:
            raise NotFoundError("That question isn't part of this session.")
        if a.revealed_at is None:
            if s.kind == "mock_interview" and not a.answer_text and not skip:
                raise ValidationFailedError("Write your answer first, or choose to skip it.")
            a.revealed_at = now
        self.db.flush()
        return s

    def submit(self, session_id: uuid.UUID, ip: str | None) -> InterviewSession:
        s = self._owned(session_id, for_update=True)
        if s.status != "in_progress":
            return s  # idempotent: a repeated submit returns the stored result
        now = self.now()
        if not self._expire_if_due(s, now):
            self._finalize(s, "submitted", now, ip)
        self.db.flush()
        return s

    def abandon(self, session_id: uuid.UUID, ip: str | None) -> InterviewSession:
        s = self._owned(session_id, for_update=True)
        if self._expire_if_due(s, self.now()):
            return s
        if s.status == "abandoned":
            return s
        if s.status != "in_progress":
            raise ConflictError("A finished session can't be abandoned.")
        self._finalize(s, "abandoned", self.now(), ip)
        self.db.flush()
        return s

    # ---------------------------------------------------------------- serialization
    def serialize_session(self, s: InterviewSession) -> dict:
        now = self.now()
        finished = s.status != "in_progress"
        mc = s.kind in MC_KINDS
        items = []
        for a in s.attempts:
            q = a.question
            item = {
                "question_id": q.id, "position": a.position, "category": q.category, "topic": q.topic, "difficulty": q.difficulty,
                "question_type": q.question_type, "question": (q.choice_prompt or q.question) if mc else q.question,
                "choices": iv.display_choices(q.choices, a.choice_order) if mc and q.choices else None,
                "selected_choice": iv.to_display(a.choice_order, a.selected_choice) if mc else None,
                "answer_text": a.answer_text, "self_rating": a.self_rating, "answered_at": a.answered_at, "revealed_at": a.revealed_at,
            }
            if finished or (not mc and a.revealed_at is not None):
                item |= {"expected_answer": q.expected_answer, "explanation": q.explanation, "example": q.example,
                         "follow_ups": q.follow_ups, "reference_url": q.reference_url, "reference_checked_on": q.reference_checked_on}
            if finished and mc:
                item |= {"correct_choice": iv.to_display(a.choice_order, q.correct_choice), "is_correct": a.is_correct}
            items.append(item)
        answered = sum(1 for a in s.attempts if a.answered_at is not None or a.self_rating is not None)
        return {
            "id": s.id, "kind": s.kind, "mock_type": s.mock_type, "status": s.status, "difficulty": s.difficulty, "filters": s.filters,
            "question_count": s.question_count, "time_limit_seconds": s.time_limit_seconds, "started_at": s.started_at,
            "deadline_at": s.deadline_at, "finished_at": s.finished_at, "server_now": now,
            "remaining_seconds": iv.remaining_seconds(now, s.deadline_at) if not finished else None,
            "score_correct": s.score_correct, "score_total": s.score_total, "percentage": iv.percentage(s.score_correct, s.score_total),
            "answered": answered, "questions": items, "summary": self._summary(s) if finished else None,
        }

    @staticmethod
    def _summary(s: InterviewSession) -> dict:
        mc = s.kind in MC_KINDS
        ratings = Counter(a.self_rating for a in s.attempts if a.self_rating)
        groups: dict[tuple[str, str], dict] = {}
        for a in s.attempts:
            q = a.question
            g = groups.setdefault((q.category, q.topic), {"category": q.category, "topic": q.topic, "total": 0,
                                                          "correct": 0 if mc else None, "needs_practice": 0})
            g["total"] += 1
            if mc:
                if a.is_correct:
                    g["correct"] += 1
                elif a.is_correct is False:
                    g["needs_practice"] += 1
            elif a.self_rating in ("partial", "needs_practice"):
                g["needs_practice"] += 1
        by_topic = sorted(groups.values(), key=lambda g: (-g["needs_practice"], g["category"], g["topic"]))
        answered = sum(1 for a in s.attempts if a.answered_at is not None or a.self_rating is not None)
        return {"answered": answered, "unanswered": len(s.attempts) - answered, "rating_counts": dict(ratings), "by_topic": by_topic,
                "topics_to_practise": [g["topic"] for g in by_topic if g["needs_practice"]]}

    def serialize_list_item(self, s: InterviewSession) -> dict:
        return {
            "id": s.id, "kind": s.kind, "mock_type": s.mock_type, "status": s.status, "difficulty": s.difficulty,
            "question_count": s.question_count,
            "answered": sum(1 for a in s.attempts if a.answered_at is not None or a.self_rating is not None),
            "time_limit_seconds": s.time_limit_seconds, "started_at": s.started_at, "deadline_at": s.deadline_at,
            "finished_at": s.finished_at, "score_correct": s.score_correct, "score_total": s.score_total,
            "percentage": iv.percentage(s.score_correct, s.score_total),
            "topics": sorted({a.question.topic for a in s.attempts}),
        }

    def list_sessions(self, *, kind: str | None = None, status: str | None = None, limit: int = 20, offset: int = 0) -> dict:
        self.expire_overdue()
        stmt = self.repo.sessions_query()
        if kind:
            stmt = stmt.where(S.kind == kind)
        if status:
            stmt = stmt.where(S.status == status)
        total = self.db.scalar(select(func.count()).select_from(stmt.order_by(None).subquery()))
        rows = self.db.scalars(stmt.order_by(S.created_at.desc()).limit(limit).offset(offset))
        return {"items": [self.serialize_list_item(s) for s in rows], "total": total, "limit": limit, "offset": offset}

    # ================================================================ history
    def list_attempts(self, *, kind: str | None = None, category: str | None = None, topic: str | None = None,
                      result: str | None = None, limit: int = 20, offset: int = 0) -> dict:
        practiced = func.coalesce(A.answered_at, A.revealed_at, S.finished_at, S.started_at)
        visible = or_(
            # graded answers only once the quiz/assessment is finished (unanswered ones count as incorrect)
            (S.kind.in_(MC_KINDS)) & (S.status.in_(FINISHED_GRADED)),
            (S.kind.notin_(MC_KINDS)) & or_(A.answered_at.isnot(None), A.self_rating.isnot(None), A.revealed_at.isnot(None)),
        )
        stmt = self.repo.owned_attempts_query().add_columns(practiced.label("practiced_at")).where(visible)
        if kind:
            stmt = stmt.where(S.kind == kind)
        if category:
            stmt = stmt.where(Q.category == category)
        if topic:
            stmt = stmt.where(Q.topic == topic)
        if result == "correct":
            stmt = stmt.where(A.is_correct.is_(True))
        elif result == "incorrect":
            stmt = stmt.where(A.is_correct.is_(False))
        elif result == "needs_practice":
            stmt = stmt.where(or_(A.is_correct.is_(False), A.self_rating.in_(("partial", "needs_practice"))))
        total = self.db.scalar(select(func.count()).select_from(stmt.order_by(None).subquery()))
        rows = self.db.execute(stmt.order_by(practiced.desc(), A.position).limit(limit).offset(offset)).all()
        items = [{
            "session_id": s.id, "session_kind": s.kind, "question_id": q.id, "question": (q.choice_prompt or q.question) if s.kind in MC_KINDS else q.question,
            "category": q.category, "topic": q.topic, "difficulty": q.difficulty, "is_correct": a.is_correct, "self_rating": a.self_rating,
            "answered": a.answered_at is not None or a.self_rating is not None, "practiced_at": at,
        } for a, s, q, at in rows]
        return {"items": items, "total": total, "limit": limit, "offset": offset}

    # ================================================================ analytics
    def _latest_ratings_by_topic(self, kind: str, ratings: tuple[str, ...]) -> Counter:
        latest = (select(A.question_id.label("qid"), A.self_rating.label("rating"))
                  .join(S, S.id == A.session_id)
                  .where(S.user_id == self.user.id, S.kind == kind, A.self_rating.isnot(None))
                  .order_by(A.question_id, A.updated_at.desc()).distinct(A.question_id).subquery())
        rows = self.db.execute(select(Q.category, Q.topic, func.count()).join(latest, latest.c.qid == Q.id)
                               .where(latest.c.rating.in_(ratings)).group_by(Q.category, Q.topic)).all()
        return Counter({(c, t): n for c, t, n in rows})

    def _topic_skills(self) -> dict[tuple[str, str], Skill]:
        rows = self.db.execute(select(Q.category, Q.topic, Q.skill_id, func.count()).where(Q.is_active.is_(True), Q.skill_id.isnot(None))
                               .group_by(Q.category, Q.topic, Q.skill_id)).all()
        best: dict[tuple[str, str], tuple[int, uuid.UUID]] = {}
        for c, t, sid, n in rows:
            if (c, t) not in best or n > best[(c, t)][0]:
                best[(c, t)] = (n, sid)
        skills = {s.id: s for s in self.db.scalars(select(Skill).where(Skill.id.in_([sid for _, sid in best.values()])))} if best else {}
        return {k: skills[sid] for k, (_, sid) in best.items() if sid in skills}

    def _suggestions(self, skill_id: uuid.UUID) -> tuple[list[dict], list[dict]]:
        """Read-only: unfinished roadmap tasks and Learning Hub resources linked to the same skill."""
        tasks = self.db.execute(
            select(LearningTask.id, LearningTask.title, LearningTask.status, LearningPath.id, LearningPath.title)
            .join(LearningModule, LearningModule.id == LearningTask.module_id)
            .join(LearningPhase, LearningPhase.id == LearningModule.phase_id)
            .join(LearningPath, LearningPath.id == LearningPhase.path_id)
            .where(LearningPath.user_id == self.user.id, LearningPath.status.in_(("active", "paused", "draft")),
                   LearningTask.skill_id == skill_id, LearningTask.status.notin_(("completed", "skipped")))
            .order_by(case((LearningPath.status == "active", 0), else_=1), LearningPhase.sort_order, LearningModule.sort_order,
                      LearningTask.sort_order)
            .limit(3)
        ).all()
        resources = self.db.execute(
            select(LearningResource.id, LearningResource.title, LearningResource.url)
            .where(LearningResource.user_id == self.user.id, LearningResource.skill_id == skill_id, LearningResource.status != "completed")
            .order_by(LearningResource.updated_at.desc()).limit(3)
        ).all()
        return ([{"id": i, "title": t, "status": st, "path_id": pid, "path_title": pt} for i, t, st, pid, pt in tasks],
                [{"id": i, "title": t, "url": u} for i, t, u in resources])

    def analytics(self) -> dict:
        ensure_catalog(self.db)
        self.expire_overdue()
        uid = self.user.id
        graded_rows = self.db.execute(
            select(Q.category, Q.topic, A.is_correct, func.coalesce(S.finished_at, A.answered_at))
            .join(A, A.question_id == Q.id).join(S, S.id == A.session_id)
            .where(S.user_id == uid, S.kind.in_(MC_KINDS), S.status.in_(FINISHED_GRADED), A.is_correct.isnot(None))
        ).all()
        stats = {(st.category, st.topic): st for st in iv.topic_stats(graded_rows)}
        fc_np = self._latest_ratings_by_topic("flashcards", ("needs_practice",))
        mock_np = self._latest_ratings_by_topic("mock_interview", ("partial", "needs_practice"))
        skills = self._topic_skills()

        topics = []
        keys = list(stats) + [k for k in (set(fc_np) | set(mock_np)) if k not in stats]
        for key in keys:
            st = stats.get(key) or iv.TopicStats(*key)
            if key not in stats:
                st.status, st.reason = "insufficient_data", "No graded quiz or assessment answers yet; based on your self-ratings only."
            skill = skills.get(key)
            wants_help = st.status in ("weak", "needs_revision") or fc_np[key] + mock_np[key] > 0
            tasks, resources = self._suggestions(skill.id) if (skill and wants_help) else ([], [])
            topics.append({
                "category": st.category, "topic": st.topic, "attempted": st.attempted, "correct": st.correct,
                "incorrect": st.attempted - st.correct, "accuracy": st.accuracy, "recent_attempted": st.recent_attempted,
                "recent_accuracy": st.recent_accuracy, "last_practiced_at": st.last_practiced_at, "status": st.status, "reason": st.reason,
                "flashcards_needs_practice": fc_np[key], "mock_needs_practice": mock_np[key],
                "skill": {"id": skill.id, "name": skill.name} if skill else None, "roadmap_tasks": tasks, "resources": resources,
            })
        order = {"weak": 0, "needs_revision": 1, "developing": 2, "insufficient_data": 3, "strong": 4}
        topics.sort(key=lambda t: (order[t["status"]], -(t["flashcards_needs_practice"] + t["mock_needs_practice"]),
                                   t["accuracy"] if t["accuracy"] is not None else 101, t["topic"]))

        practised = {(t["category"], t["topic"]) for t in topics}
        catalogue_topics = self.db.execute(select(Q.category, Q.topic).where(Q.is_active.is_(True)).distinct()).all()
        untested = sorted(t for c, t in catalogue_topics if (c, t) not in practised and (c, t) not in stats)

        by_kind = dict(self.db.execute(select(S.kind, func.count()).where(S.user_id == uid, S.status.in_(FINISHED_GRADED))
                                       .group_by(S.kind)).all())
        fc_reviewed, fc_known = self.db.execute(
            select(func.count(), func.count().filter(A.self_rating == "known")).join(S, S.id == A.session_id)
            .where(S.user_id == uid, S.kind == "flashcards", A.self_rating.isnot(None))
        ).one()
        mock_answered = self.db.scalar(select(func.count()).select_from(A).join(S, S.id == A.session_id)
                                       .where(S.user_id == uid, S.kind == "mock_interview", A.answered_at.isnot(None)))
        practised_q = self.db.scalar(select(func.count(func.distinct(A.question_id))).join(S, S.id == A.session_id)
                                     .where(S.user_id == uid, or_(A.answered_at.isnot(None), A.self_rating.isnot(None))))
        catalogue_n = self.db.scalar(select(func.count()).select_from(Q).where(Q.is_active.is_(True)))
        since = self.now() - timedelta(days=30)
        day = cast(func.timezone(self.settings.app_timezone, func.coalesce(A.answered_at, A.revealed_at)), Date)
        days = self.db.scalar(select(func.count(func.distinct(day))).join(S, S.id == A.session_id)
                              .where(S.user_id == uid, func.coalesce(A.answered_at, A.revealed_at) >= since))
        graded = len(graded_rows)
        correct = sum(1 for r in graded_rows if r[2])
        trend_rows = list(self.db.scalars(self.repo.sessions_query().where(S.kind.in_(MC_KINDS), S.status.in_(FINISHED_GRADED))
                                          .order_by(S.finished_at.desc()).limit(10)))
        active = list(self.db.scalars(self.repo.sessions_query().where(S.status == "in_progress").order_by(S.created_at.desc()).limit(5)))
        return {
            "totals": {
                "sessions_completed": sum(by_kind.values()), "sessions_by_kind": by_kind, "graded_answers": graded,
                "correct_answers": correct, "accuracy": iv.percentage(correct, graded), "flashcards_reviewed": fc_reviewed,
                "flashcards_known": fc_known, "mock_questions_answered": mock_answered, "questions_practised": practised_q,
                "catalogue_questions": catalogue_n, "practice_days_last_30": days,
            },
            "topics": topics,
            "untested_topics": untested,
            "trend": [{"session_id": s.id, "kind": s.kind, "finished_at": s.finished_at,
                       "percentage": iv.percentage(s.score_correct, s.score_total)} for s in reversed(trend_rows)],
            "thresholds": {"min_attempts": iv.MIN_ATTEMPTS, "recent_window": iv.RECENT_WINDOW, "weak_below": iv.WEAK_BELOW,
                           "revise_below": iv.REVISE_BELOW, "strong_from": iv.STRONG_FROM},
            "active_sessions": [self.serialize_list_item(s) for s in active],
        }
