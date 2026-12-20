from __future__ import annotations

import uuid
from typing import Literal

from fastapi import APIRouter, Query, status

from app.api.deps import DB, AppSettings, Client, Current
from app.api.v1.endpoints.jobpilot import _limit, ai_limiter
from app.core.errors import ValidationFailedError
from app.integrations.llm import LLMClient, LLMError
from app.schemas.interview import (
    AiFeedbackIn,
    AiFeedbackOut,
    AnalyticsOut,
    AnswersIn,
    AttemptPage,
    BookmarkOut,
    Difficulty,
    QuestionDetail,
    QuestionPage,
    QuestionType,
    RevealIn,
    SessionCreate,
    SessionKind,
    SessionOut,
    SessionPage,
    SessionStatus,
    TopicsOut,
)
from app.services import audit
from app.services.interview import InterviewService

router = APIRouter(prefix="/interview", tags=["interview preparation"])

def _svc(db, current, settings) -> InterviewService:
    return InterviewService(db, current.user, settings)


# ---------------------------------------------------------------- question bank
@router.get("/questions", response_model=QuestionPage, summary="Search and filter the question bank")
def list_questions(
    current: Current, db: DB, settings: AppSettings,
    q: str | None = Query(None, max_length=100), category: str | None = Query(None, max_length=120), topic: str | None = Query(None, max_length=120),
    difficulty: Difficulty | None = None, question_type: QuestionType | None = None, has_choices: bool | None = None,
    bookmarked: bool | None = None, attempted: bool | None = None,
    sort: Literal["recommended", "difficulty", "difficulty_desc", "recent"] = "recommended",
    limit: int = Query(20, ge=1, le=100), offset: int = Query(0, ge=0),
):
    out = _svc(db, current, settings).list_questions(q=q, category=category, topic=topic, difficulty=difficulty,
                                                     question_type=question_type, has_choices=has_choices, bookmarked=bookmarked,
                                                     attempted=attempted, sort=sort, limit=limit, offset=offset)
    db.commit()  # persists a catalogue sync, if one ran
    return out


@router.get("/questions/{question_id}", response_model=QuestionDetail, summary="Full answer, explanation and example")
def get_question(question_id: uuid.UUID, current: Current, db: DB, settings: AppSettings):
    out = _svc(db, current, settings).get_question(question_id)
    db.commit()
    return out


@router.put("/questions/{question_id}/bookmark", response_model=BookmarkOut, summary="Mark a question for later practice")
def bookmark(question_id: uuid.UUID, current: Current, db: DB, settings: AppSettings, client: Client):
    out = _svc(db, current, settings).set_bookmark(question_id, True, client.ip)
    db.commit()
    return out


@router.delete("/questions/{question_id}/bookmark", response_model=BookmarkOut)
def unbookmark(question_id: uuid.UUID, current: Current, db: DB, settings: AppSettings, client: Client):
    out = _svc(db, current, settings).set_bookmark(question_id, False, client.ip)
    db.commit()
    return out


@router.get("/topics", response_model=TopicsOut, summary="Categories and topics with question counts")
def topics(current: Current, db: DB, settings: AppSettings):
    out = _svc(db, current, settings).topics()
    db.commit()
    return out


# ---------------------------------------------------------------- sessions
@router.post("/sessions", response_model=SessionOut, status_code=status.HTTP_201_CREATED,
             summary="Start flashcards, a quiz, a timed assessment or a mock interview")
def create_session(body: SessionCreate, current: Current, db: DB, settings: AppSettings, client: Client):
    svc = _svc(db, current, settings)
    s = svc.create_session(body, client.ip)
    db.commit()
    db.refresh(s)
    return svc.serialize_session(s)


@router.get("/sessions", response_model=SessionPage, summary="Your practice sessions")
def list_sessions(
    current: Current, db: DB, settings: AppSettings,
    kind: SessionKind | None = None, status_: SessionStatus | None = Query(None, alias="status"),
    limit: int = Query(20, ge=1, le=50), offset: int = Query(0, ge=0),
):
    out = _svc(db, current, settings).list_sessions(kind=kind, status=status_, limit=limit, offset=offset)
    db.commit()  # persists any lazily expired assessments
    return out


@router.get("/sessions/{session_id}", response_model=SessionOut, summary="A session; answer keys only after it is finished")
def get_session(session_id: uuid.UUID, current: Current, db: DB, settings: AppSettings):
    svc = _svc(db, current, settings)
    s = svc.get_session(session_id)
    db.commit()
    return svc.serialize_session(s)


@router.post("/sessions/{session_id}/answers", response_model=SessionOut, summary="Save answers (safe to call repeatedly)")
def save_answers(session_id: uuid.UUID, body: AnswersIn, current: Current, db: DB, settings: AppSettings):
    svc = _svc(db, current, settings)
    s = svc.save_answers(session_id, body)
    db.commit()
    return svc.serialize_session(s)


@router.post("/sessions/{session_id}/questions/{question_id}/reveal", response_model=SessionOut,
             summary="Reveal the expected answer (flashcards and mock interviews only)")
def reveal(session_id: uuid.UUID, question_id: uuid.UUID, current: Current, db: DB, settings: AppSettings,
           body: RevealIn | None = None):
    svc = _svc(db, current, settings)
    s = svc.reveal(session_id, question_id, bool(body and body.skip))
    db.commit()
    return svc.serialize_session(s)


@router.post("/sessions/{session_id}/questions/{question_id}/ai-feedback", response_model=AiFeedbackOut,
             summary="Optional: AI feedback on your mock interview answer (after you reveal the reference; nothing is saved)")
def ai_feedback(session_id: uuid.UUID, question_id: uuid.UUID, body: AiFeedbackIn, current: Current, db: DB,
                settings: AppSettings, client: Client):
    a = _svc(db, current, settings).attempt_for_feedback(session_id, question_id)
    if not settings.llm_configured:
        raise ValidationFailedError("AI feedback is off. Set LLM_PROVIDER and LLM_API_KEY in .env to enable it.")
    _limit(ai_limiter, f"ai:{current.user.id}", "AI")
    q = a.question
    reference = q.expected_answer + (f"\n\nWhy: {q.explanation}" if q.explanation else "")
    try:
        feedback = LLMClient(settings.llm_provider, settings.llm_api_key, settings.llm_model).interview_feedback(
            q.question, reference, a.answer_text or "")
    except LLMError as exc:
        raise ValidationFailedError(str(exc)) from exc
    audit.record(db, "interview.ai_feedback", user_id=current.user.id, entity_type="interview_session", entity_id=session_id,
                 ip_address=client.ip, details={"question": q.catalog_key, "provider": settings.llm_provider})
    db.commit()
    return {"feedback": feedback, "provider": settings.llm_provider,
            "note": "AI feedback is practice advice and can be wrong. Compare it with the reference answer; nothing was saved."}


@router.post("/sessions/{session_id}/submit", response_model=SessionOut, summary="Finish and score on the server (idempotent)")
def submit(session_id: uuid.UUID, current: Current, db: DB, settings: AppSettings, client: Client):
    svc = _svc(db, current, settings)
    s = svc.submit(session_id, client.ip)
    db.commit()
    return svc.serialize_session(s)


@router.post("/sessions/{session_id}/abandon", response_model=SessionOut, summary="Stop a session without scoring it")
def abandon(session_id: uuid.UUID, current: Current, db: DB, settings: AppSettings, client: Client):
    svc = _svc(db, current, settings)
    s = svc.abandon(session_id, client.ip)
    db.commit()
    return svc.serialize_session(s)


# ---------------------------------------------------------------- history & analytics
@router.get("/attempts", response_model=AttemptPage, summary="Practice history, one row per question attempted")
def list_attempts(
    current: Current, db: DB, settings: AppSettings,
    kind: SessionKind | None = None, category: str | None = Query(None, max_length=120), topic: str | None = Query(None, max_length=120),
    result: Literal["correct", "incorrect", "needs_practice"] | None = None,
    limit: int = Query(20, ge=1, le=100), offset: int = Query(0, ge=0),
):
    return _svc(db, current, settings).list_attempts(kind=kind, category=category, topic=topic, result=result, limit=limit, offset=offset)


@router.get("/analytics", response_model=AnalyticsOut, summary="Dashboard totals and weak-topic analysis from your real attempts")
def analytics(current: Current, db: DB, settings: AppSettings):
    out = _svc(db, current, settings).analytics()
    db.commit()
    return out
