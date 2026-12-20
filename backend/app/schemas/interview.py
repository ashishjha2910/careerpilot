"""Request/response models for Interview Preparation (Step 6).

Request bodies extend StrictInput (unknown fields rejected) so a client can't send scores, correctness,
deadlines or ownership fields. Response models never include the answer key for a running quiz or
assessment: those fields are only filled by the service once the session is finished.
"""

from __future__ import annotations

import uuid
from datetime import date, datetime
from typing import Annotated, Literal

from pydantic import BaseModel, Field, StringConstraints, field_validator, model_validator

from app.schemas.common import StrictInput

Difficulty = Literal["beginner", "intermediate", "advanced"]
QuestionType = Literal["conceptual", "practical", "scenario", "behavioural", "multiple_choice"]
SessionKind = Literal["flashcards", "quiz", "assessment", "mock_interview"]
SessionStatus = Literal["in_progress", "submitted", "expired", "abandoned"]
MockType = Literal["technical", "behavioural", "system_design", "networking_infrastructure", "security_operations", "cloud_devops"]
SelfRating = Literal["known", "partial", "needs_practice"]
Pool = Literal["all", "bookmarked", "needs_practice", "unattempted"]
TopicStatus = Literal["weak", "needs_revision", "developing", "insufficient_data", "strong"]

Label = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]


class SkillRef(BaseModel):
    id: uuid.UUID
    name: str


# ------------------------------------------------------------------ question bank
class QuestionListItem(BaseModel):
    id: uuid.UUID
    category: str
    topic: str
    difficulty: Difficulty
    question_type: QuestionType
    question: str
    tags: list[str]
    has_choices: bool
    has_reference: bool
    bookmarked: bool
    attempts: int
    last_practiced_at: datetime | None
    last_self_rating: SelfRating | None
    created_at: datetime


class QuestionPage(BaseModel):
    items: list[QuestionListItem]
    total: int
    limit: int
    offset: int


class QuestionDetail(QuestionListItem):
    expected_answer: str
    explanation: str | None
    example: str | None
    follow_ups: list[str]
    reference_url: str | None
    # Date someone actually opened the reference link; None means it has not been checked.
    reference_checked_on: date | None
    skill: SkillRef | None
    graded_attempts: int
    graded_correct: int


class TopicCount(BaseModel):
    topic: str
    questions: int
    multiple_choice: int


class CategoryTopics(BaseModel):
    category: str
    questions: int
    multiple_choice: int
    topics: list[TopicCount]


class TopicsOut(BaseModel):
    categories: list[CategoryTopics]
    total_questions: int
    total_multiple_choice: int


class BookmarkOut(BaseModel):
    question_id: uuid.UUID
    bookmarked: bool


# ------------------------------------------------------------------ sessions
class SessionCreate(StrictInput):
    kind: SessionKind
    mock_type: MockType | None = None
    categories: list[Label] = Field(default_factory=list, max_length=10)
    topics: list[Label] = Field(default_factory=list, max_length=40)
    difficulty: Difficulty | None = None  # None = mixed
    question_count: int | None = Field(None, ge=1, le=50)
    time_limit_minutes: int | None = Field(None, ge=1, le=180)
    pool: Pool = "all"

    @model_validator(mode="after")
    def _rules(self) -> SessionCreate:
        if (self.kind == "mock_interview") != (self.mock_type is not None):
            raise ValueError("Choose an interview type for mock interviews (and only for mock interviews).")
        if (self.kind == "assessment") != (self.time_limit_minutes is not None):
            raise ValueError("A time limit is required for timed assessments and not allowed for other practice.")
        self.categories = list(dict.fromkeys(self.categories))
        self.topics = list(dict.fromkeys(self.topics))
        return self


class AnswerIn(StrictInput):
    question_id: uuid.UUID
    # Displayed option position (0-based) for quizzes and assessments. null clears the answer.
    choice: int | None = Field(None, ge=0, le=5)
    answer_text: Annotated[str, StringConstraints(max_length=10_000)] | None = None
    self_rating: SelfRating | None = None


class AnswersIn(StrictInput):
    answers: list[AnswerIn] = Field(min_length=1, max_length=50)

    @model_validator(mode="after")
    def _unique(self) -> AnswersIn:
        ids = [a.question_id for a in self.answers]
        if len(ids) != len(set(ids)):
            raise ValueError("Each question may appear only once per request.")
        return self


class RevealIn(StrictInput):
    # Mock interviews: reveal without writing an answer (recorded as skipped).
    skip: bool = False


class AttemptOut(BaseModel):
    question_id: uuid.UUID
    position: int
    category: str
    topic: str
    difficulty: Difficulty
    question_type: QuestionType
    question: str
    choices: list[str] | None = None          # display order (quiz/assessment only)
    selected_choice: int | None = None        # display position
    answer_text: str | None = None
    self_rating: SelfRating | None = None
    answered_at: datetime | None = None
    revealed_at: datetime | None = None
    # Filled only after the session is finished, or after reveal in flashcards/mock interviews.
    expected_answer: str | None = None
    explanation: str | None = None
    example: str | None = None
    follow_ups: list[str] | None = None
    reference_url: str | None = None
    reference_checked_on: date | None = None
    correct_choice: int | None = None         # display position; quiz/assessment, after submit only
    is_correct: bool | None = None            # computed by the server on submit


class TopicResult(BaseModel):
    category: str
    topic: str
    total: int
    correct: int | None = None
    needs_practice: int


class SessionSummary(BaseModel):
    answered: int
    unanswered: int
    rating_counts: dict[str, int]
    by_topic: list[TopicResult]
    topics_to_practise: list[str]


class SessionOut(BaseModel):
    id: uuid.UUID
    kind: SessionKind
    mock_type: MockType | None
    status: SessionStatus
    difficulty: Difficulty | None
    filters: dict
    question_count: int
    time_limit_seconds: int | None
    started_at: datetime
    deadline_at: datetime | None
    finished_at: datetime | None
    server_now: datetime
    remaining_seconds: int | None
    score_correct: int | None
    score_total: int | None
    percentage: float | None
    answered: int
    questions: list[AttemptOut]
    summary: SessionSummary | None


class SessionListItem(BaseModel):
    id: uuid.UUID
    kind: SessionKind
    mock_type: MockType | None
    status: SessionStatus
    difficulty: Difficulty | None
    question_count: int
    answered: int
    time_limit_seconds: int | None
    started_at: datetime
    deadline_at: datetime | None
    finished_at: datetime | None
    score_correct: int | None
    score_total: int | None
    percentage: float | None
    topics: list[str]


class SessionPage(BaseModel):
    items: list[SessionListItem]
    total: int
    limit: int
    offset: int


# ------------------------------------------------------------------ history & analytics
class AttemptHistoryItem(BaseModel):
    session_id: uuid.UUID
    session_kind: SessionKind
    question_id: uuid.UUID
    question: str
    category: str
    topic: str
    difficulty: Difficulty
    is_correct: bool | None
    self_rating: SelfRating | None
    answered: bool
    practiced_at: datetime


class AttemptPage(BaseModel):
    items: list[AttemptHistoryItem]
    total: int
    limit: int
    offset: int


class TaskSuggestion(BaseModel):
    id: uuid.UUID
    title: str
    path_id: uuid.UUID
    path_title: str
    status: str


class ResourceSuggestion(BaseModel):
    id: uuid.UUID
    title: str
    url: str


class TopicAnalysis(BaseModel):
    category: str
    topic: str
    attempted: int
    correct: int
    incorrect: int
    accuracy: float | None
    recent_attempted: int
    recent_accuracy: float | None
    last_practiced_at: datetime | None
    status: TopicStatus
    reason: str
    flashcards_needs_practice: int
    mock_needs_practice: int
    skill: SkillRef | None
    roadmap_tasks: list[TaskSuggestion]
    resources: list[ResourceSuggestion]


class TrendPoint(BaseModel):
    session_id: uuid.UUID
    kind: SessionKind
    finished_at: datetime
    percentage: float | None


class AnalyticsTotals(BaseModel):
    sessions_completed: int
    sessions_by_kind: dict[str, int]
    graded_answers: int
    correct_answers: int
    accuracy: float | None
    flashcards_reviewed: int
    flashcards_known: int
    mock_questions_answered: int
    questions_practised: int
    catalogue_questions: int
    practice_days_last_30: int


class Thresholds(BaseModel):
    min_attempts: int
    recent_window: int
    weak_below: float
    revise_below: float
    strong_from: float


class AnalyticsOut(BaseModel):
    totals: AnalyticsTotals
    topics: list[TopicAnalysis]
    untested_topics: list[str]
    trend: list[TrendPoint]
    thresholds: Thresholds
    active_sessions: list[SessionListItem]


class AiFeedbackIn(StrictInput):
    # The learner confirms that the question, the reference answer and their own answer go to the AI provider.
    consent_to_send: bool

    @field_validator("consent_to_send")
    @classmethod
    def _must_consent(cls, v: bool) -> bool:
        if not v:
            raise ValueError("Confirm that the question, the reference answer and your answer may be sent to the AI provider.")
        return v


class AiFeedbackOut(BaseModel):
    feedback: str
    provider: str
    note: str
