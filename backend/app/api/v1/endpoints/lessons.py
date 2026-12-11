"""Built-in study lessons (read-only content shipped with the app) and the optional AI tutor."""

from __future__ import annotations

from fastapi import APIRouter, Path
from pydantic import BaseModel, Field, field_validator

from app.api.deps import DB, AppSettings, Client, Current
from app.api.v1.endpoints.jobpilot import _limit, ai_limiter
from app.content.lessons import all_lessons, roadmap_order
from app.core.errors import NotFoundError, ValidationFailedError
from app.integrations.llm import LLMClient, LLMError
from app.schemas.common import StrictInput
from app.services import audit

router = APIRouter(prefix="/lessons", tags=["lessons"])
SlugPath = Path(pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$", max_length=80)


class LessonSummaryOut(BaseModel):
    slug: str
    title: str
    summary: str
    minutes: int
    matches: list[str]


class LessonOut(LessonSummaryOut):
    body: str


class ExplainIn(StrictInput):
    question: str = Field(min_length=3, max_length=500)
    # The learner confirms that the question and the lesson text are sent to the configured AI provider.
    consent_to_send: bool

    @field_validator("consent_to_send")
    @classmethod
    def _must_consent(cls, v: bool) -> bool:
        if not v:
            raise ValueError("Confirm that the question and lesson text may be sent to the AI provider.")
        return v


class ExplainOut(BaseModel):
    answer: str
    provider: str
    note: str


def _get(slug: str) -> dict:
    lesson = all_lessons().get(slug)
    if lesson is None:
        raise NotFoundError("Lesson not found.")
    return lesson


@router.get("", response_model=list[LessonSummaryOut], summary="All built-in lessons (no body)")
def list_lessons(current: Current):
    return [{k: v for k, v in lesson.items() if k != "body"} for lesson in roadmap_order()]


@router.get("/{slug}", response_model=LessonOut, summary="One built-in lesson, as Markdown")
def get_lesson(current: Current, slug: str = SlugPath):
    return _get(slug)


@router.post("/{slug}/explain", response_model=ExplainOut,
             summary="Optional: ask the configured AI to explain part of a lesson (nothing is saved)")
def explain(body: ExplainIn, current: Current, db: DB, settings: AppSettings, client: Client, slug: str = SlugPath):
    lesson = _get(slug)
    if not settings.llm_configured:
        raise ValidationFailedError("AI explanations are off. Set LLM_PROVIDER and LLM_API_KEY in .env to enable them.")
    _limit(ai_limiter, f"ai:{current.user.id}", "AI")
    llm = LLMClient(settings.llm_provider, settings.llm_api_key, settings.llm_model)
    try:
        answer = llm.explain_lesson(lesson["title"], lesson["body"], body.question)
    except LLMError as exc:
        raise ValidationFailedError(str(exc)) from exc
    audit.record(db, "lesson.ai_explain", user_id=current.user.id, entity_type="lesson", entity_id=None,
                 ip_address=client.ip, details={"lesson": slug, "provider": settings.llm_provider})
    db.commit()
    return {"answer": answer, "provider": settings.llm_provider,
            "note": "AI explanation: it can be wrong. Check it against the lesson and official docs; nothing was saved."}
