"""JobPilot job inventory (Step 7): ingest, de-duplicate, analyse, score, list, triage, import.

Rules:
- Every query is scoped to the signed-in user; another user's job id is a 404.
- Duplicates are caught three ways: (source, external id), canonical URL, then description fingerprint.
  A duplicate that brings a description the stored job lacks enriches the stored job instead of creating a new one.
- Matching is deterministic (app.core.matching) and explainable; the score is a recommendation, never an action.
- Profile skill levels are read, never written. A job's skills are stored as job_skills linked to the shared catalogue.
"""

from __future__ import annotations

import uuid
from collections.abc import Callable
from datetime import UTC, date, datetime
from decimal import Decimal
from zoneinfo import ZoneInfo

from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core import jd_analysis, jobtext, matching
from app.core.config import Settings
from app.core.errors import NotFoundError, ValidationFailedError
from app.core.page_import import ImportBlocked, PageJob, import_page
from app.database.models import Application, Job, JobMatch, JobSkill, JobSource, Resume, Skill, User, UserProfile
from app.repositories.profiles import SkillRepository
from app.services import audit
from app.services.profile import ProfileService

MODEL_NAME = "deterministic-v1"
MIN_DESCRIPTION = 50
TRIAGE_FROM = {"discovered", "recommended", "saved", "on_hold"}  # statuses the inventory may move between
SORTS = ("score", "newest", "company")


def _like(q: str) -> str:
    return "%" + q.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"


def _num(v: Decimal | float | None) -> float | None:
    return None if v is None else float(v)


class JobService:
    def __init__(self, db: Session, user: User, settings: Settings):
        self.db = db
        self.user = user
        self.settings = settings
        self.tz = ZoneInfo(settings.app_timezone)
        self.skills = SkillRepository(db)
        self._facts: matching.ProfileFacts | None = None
        self._profile: UserProfile | None = None
        self._vocab: list | None = None

    # ------------------------------------------------------------------ helpers
    def today(self) -> date:
        return datetime.now(self.tz).date()

    @property
    def thresholds(self) -> tuple[int, int, int]:
        s = self.settings
        return (s.match_strong_threshold, s.match_review_threshold, s.match_possible_threshold)

    def profile(self) -> UserProfile:
        if self._profile is None:
            self._profile = ProfileService(self.db, self.user).get()
        return self._profile

    def profile_facts(self) -> matching.ProfileFacts:
        if self._facts is not None:
            return self._facts
        p = self.profile()
        levels: dict[str, str] = {}
        for ps in p.skills:
            for key in (ps.skill.normalized_name, *(ps.skill.aliases or [])):
                levels[key.lower()] = ps.proficiency
        prefs = p.employment_preferences or {}
        years = matching.experience_years([(e.start_date, e.end_date, e.employment_type) for e in p.experience], self.today())
        self._facts = matching.ProfileFacts(
            skills=levels, years=years, locations=list(p.preferred_locations or []) + ([p.location] if p.location else []),
            work_modes=list(prefs.get("work_modes") or []), willing_to_relocate=prefs.get("willing_to_relocate"),
            has_degree=bool(p.education),
        )
        return self._facts

    def _vocabulary(self) -> list:
        if self._vocab is None:
            catalogue = {name: list(aliases or []) for name, aliases in self.db.execute(select(Skill.name, Skill.aliases))}
            self._vocab = jd_analysis.build_vocabulary(catalogue)
        return self._vocab

    def _source(self, key: str) -> JobSource:
        src = self.db.scalar(select(JobSource).where(JobSource.key == key))
        if src is None:  # seeded by migration 0001; missing only if someone deleted rows by hand
            raise ValidationFailedError(f"Job source '{key}' is not set up.")
        return src

    def _audit(self, action: str, job_id: uuid.UUID | None, ip: str | None, **details) -> None:
        audit.record(self.db, action, user_id=self.user.id, entity_type="job", entity_id=job_id, ip_address=ip,
                     details=details or None)

    # ------------------------------------------------------------------ duplicates + ingest
    def find_duplicate(self, source_id: uuid.UUID, external_id: str | None, canonical: str | None, fp: str | None) -> Job | None:
        base = select(Job).where(Job.user_id == self.user.id)
        if external_id:
            hit = self.db.scalar(base.where(Job.source_id == source_id, Job.external_id == external_id))
            if hit:
                return hit
        if canonical:
            hit = self.db.scalar(base.where(Job.canonical_url == canonical))
            if hit:
                return hit
        if fp:
            return self.db.scalar(base.where(Job.description_fingerprint == fp).order_by(Job.discovered_at).limit(1))
        return None

    def ingest(self, *, source_key: str, title: str, company: str, location: str | None = None, url: str | None = None,
               description: str | None = None, is_remote: bool = False, posted_at: datetime | None = None,
               external_id: str | None = None, metadata: dict | None = None) -> tuple[Job, bool]:
        """Create or enrich a job. Returns (job, created). Caller commits."""
        source = self._source(source_key)
        title, company = title.strip()[:300], company.strip()[:300]
        canonical = jobtext.canonical_url(url) if url else None
        if url and canonical is None:
            url = None  # non-http(s) link: never stored
        external_id = (external_id or (jobtext.external_id_for(source_key, url) if url else None) or None)
        desc = (description or "").strip() or None
        fp = jobtext.fingerprint(desc, company, title)

        existing = self.find_duplicate(source.id, external_id, canonical, fp)
        if existing is not None:
            if desc and existing.description_status != "available" and len(desc) >= MIN_DESCRIPTION:
                existing.description_text = desc
                existing.description_fingerprint = fp
                existing.description_status = "available"
                self.analyze_and_score(existing)
            return existing, False

        job = Job(
            user_id=self.user.id, source_id=source.id, external_id=external_id[:200] if external_id else None,
            canonical_url=canonical[:1000] if canonical else None, application_url=url[:2000] if url else None,
            title=title, company_name=company, location=(location or None) and location[:300], is_remote=is_remote,
            description_text=desc, description_fingerprint=fp,
            description_status="available" if desc and len(desc) >= MIN_DESCRIPTION else "missing",
            posted_at=posted_at, raw_metadata=dict(metadata or {}),
        )
        try:
            with self.db.begin_nested():
                self.db.add(job)
                self.db.flush()
        except IntegrityError:
            # Lost a race with a concurrent import of the same posting: return the row that won.
            again = self.find_duplicate(source.id, external_id, canonical, None)
            if again is None:
                raise
            return again, False
        self.analyze_and_score(job)
        return job, True

    # ------------------------------------------------------------------ analysis + matching
    def analyze_and_score(self, job: Job) -> JobMatch:
        text = job.description_text or ""
        analysis = jd_analysis.analyze(text, job.title, vocab=self._vocabulary())
        # Job skills (replace the previous analysis)
        job.skills.clear()
        self.db.flush()
        seen: set[tuple[str, str]] = set()
        for s in analysis.skills:
            key = (s.name.lower(), s.requirement)
            if key in seen:
                continue
            seen.add(key)
            skill = self.skills.get_or_create(s.name)
            job.skills.append(JobSkill(raw_name=s.name[:120], requirement_type=s.requirement, skill_id=skill.id))
        if analysis.experience_min is not None:
            job.experience_min_years = Decimal(str(analysis.experience_min))
            job.experience_max_years = Decimal(str(analysis.experience_max)) if analysis.experience_max is not None else None
            job.experience_text = (analysis.experience_text or "")[:200] or None
        if analysis.work_mode == "remote":
            job.is_remote = True
        if analysis.salary_text and not job.salary_text:
            job.salary_text = analysis.salary_text[:200]
        meta = dict(job.raw_metadata or {})
        meta["analysis"] = analysis.to_dict()
        job.raw_metadata = meta
        self.db.flush()
        return self.score(job)

    def _job_facts(self, job: Job) -> matching.JobFacts:
        analysis = (job.raw_metadata or {}).get("analysis") or {}
        reqs = []
        for js in job.skills:
            skill = self.db.get(Skill, js.skill_id) if js.skill_id else None
            normalized = skill.normalized_name if skill else js.raw_name.lower()
            reqs.append(matching.Requirement(name=js.raw_name, normalized=normalized, requirement=js.requirement_type))
        return matching.JobFacts(
            requirements=reqs, experience_min=_num(job.experience_min_years), experience_max=_num(job.experience_max_years),
            work_mode=analysis.get("work_mode"), is_remote=job.is_remote, location=job.location,
            degree_required=bool(analysis.get("degree_required")),
        )

    def score(self, job: Job) -> JobMatch:
        result = matching.compute(self.profile_facts(), self._job_facts(job), thresholds=self.thresholds)
        reasons = list(result.reasons)
        if job.description_status != "available":
            reasons.insert(0, "No job description yet, so this is based on the title only. Import the posting to refine it.")
        profile_id = self.profile().id
        m = self.db.scalar(select(JobMatch).where(JobMatch.job_id == job.id, JobMatch.profile_id == profile_id))
        if m is None:
            m = JobMatch(job_id=job.id, profile_id=profile_id)
            self.db.add(m)
        m.overall_score, m.skill_score = Decimal(str(result.overall)), Decimal(str(result.skills))
        m.experience_score, m.location_score = Decimal(str(result.experience)), Decimal(str(result.location))
        m.eligibility_score = Decimal(str(result.eligibility))
        m.weights, m.recommendation = result.weights, result.recommendation
        m.hard_eligibility_passed = result.hard_eligibility_passed
        m.matched_skills, m.missing_skills = result.matched, result.missing
        m.explanation = "\n".join(reasons)
        m.model_name = MODEL_NAME
        m.computed_at = datetime.now(UTC)
        if job.status in ("discovered", "recommended"):
            job.status = "recommended" if result.overall >= self.thresholds[1] else "discovered"
        self.db.flush()
        return m

    def rescore_all(self, ip: str | None) -> int:
        jobs = list(self.db.scalars(select(Job).where(Job.user_id == self.user.id)))
        for job in jobs:
            self.score(job)
        self._audit("job.rescore", None, ip, count=len(jobs))
        return len(jobs)

    # ------------------------------------------------------------------ reads
    def get(self, job_id: uuid.UUID) -> Job:
        job = self.db.scalar(select(Job).where(Job.id == job_id, Job.user_id == self.user.id))
        if job is None:
            raise NotFoundError("Job not found.")
        return job

    def match_for(self, job: Job) -> JobMatch | None:
        return self.db.scalar(select(JobMatch).where(JobMatch.job_id == job.id, JobMatch.profile_id == self.profile().id))

    @staticmethod
    def serialize_match(m: JobMatch | None) -> dict | None:
        if m is None:
            return None
        return {
            "overall": float(m.overall_score), "skills": float(m.skill_score), "experience": float(m.experience_score),
            "location": float(m.location_score), "eligibility": float(m.eligibility_score), "recommendation": m.recommendation,
            "hard_eligibility_passed": m.hard_eligibility_passed, "matched": m.matched_skills or [], "missing": m.missing_skills or [],
            "reasons": (m.explanation or "").split("\n") if m.explanation else [], "weights": m.weights or {},
            "computed_at": m.computed_at,
        }

    @staticmethod
    def _item(job: Job, m: JobMatch | None, app_id: uuid.UUID | None) -> dict:
        return {
            "id": job.id, "title": job.title, "company_name": job.company_name, "location": job.location, "is_remote": job.is_remote,
            "source": job.source.key, "source_name": job.source.display_name, "status": job.status,
            "score": float(m.overall_score) if m else None, "recommendation": m.recommendation if m else None,
            "salary_text": job.salary_text, "has_description": job.description_status == "available",
            "discovered_at": job.discovered_at, "posted_at": job.posted_at, "application_id": app_id, "is_sample": job.is_sample,
        }

    def list_jobs(self, *, q: str | None = None, status: str | None = None, source: str | None = None,
                  recommendation: str | None = None, min_score: float | None = None, remote: bool | None = None,
                  include_closed: bool = False, sort: str = "score", limit: int = 20, offset: int = 0) -> dict:
        profile_id = self.profile().id
        conds = [Job.user_id == self.user.id]
        if q:
            conds.append(or_(Job.title.ilike(_like(q)), Job.company_name.ilike(_like(q)), Job.location.ilike(_like(q))))
        if status:
            conds.append(Job.status == status)
        elif not include_closed:
            conds.append(Job.status.notin_(("rejected", "withdrawn")))
        if source:
            conds.append(JobSource.key == source)
        if recommendation:
            conds.append(JobMatch.recommendation == recommendation)
        if min_score is not None:
            conds.append(JobMatch.overall_score >= min_score)
        if remote is not None:
            conds.append(Job.is_remote.is_(remote))
        match_on = (JobMatch.job_id == Job.id) & (JobMatch.profile_id == profile_id)
        total = self.db.scalar(
            select(func.count(Job.id)).select_from(Job).join(JobSource, JobSource.id == Job.source_id)
            .outerjoin(JobMatch, match_on).where(*conds)
        ) or 0
        stmt = (
            select(Job, JobMatch, Application.id)
            .join(JobSource, JobSource.id == Job.source_id)
            .outerjoin(JobMatch, match_on)
            .outerjoin(Application, Application.job_id == Job.id)
            .where(*conds)
        )
        order = {
            "score": (JobMatch.overall_score.desc().nulls_last(), Job.discovered_at.desc()),
            "newest": (Job.discovered_at.desc(),),
            "company": (func.lower(Job.company_name), Job.discovered_at.desc()),
        }[sort if sort in SORTS else "score"]
        rows = self.db.execute(stmt.order_by(*order, Job.id).limit(limit).offset(offset)).all()
        return {"items": [self._item(j, m, a) for j, m, a in rows], "total": total, "limit": limit, "offset": offset}

    def detail(self, job: Job) -> dict:
        m = self.match_for(job)
        app_id = self.db.scalar(select(Application.id).where(Application.job_id == job.id))
        levels = self.profile_facts().skills
        skills = []
        for js in sorted(job.skills, key=lambda s: (s.requirement_type != "mandatory", s.raw_name.lower())):
            skill = self.db.get(Skill, js.skill_id) if js.skill_id else None
            key = skill.normalized_name if skill else js.raw_name.lower()
            skills.append({"name": js.raw_name, "requirement": js.requirement_type, "profile_level": levels.get(key)})
        analysis = (job.raw_metadata or {}).get("analysis") or {}
        resumes = [{"id": r.id, "title": r.title, "version": r.version, "created_at": r.created_at} for r in self.db.scalars(
            select(Resume).where(Resume.user_id == self.user.id, Resume.job_id == job.id, Resume.kind == "resume")
            .order_by(Resume.version.desc()))]
        return {
            **self._item(job, m, app_id),
            "canonical_url": job.canonical_url, "application_url": job.application_url, "description_text": job.description_text,
            "description_status": job.description_status, "experience_text": job.experience_text,
            "experience_min_years": _num(job.experience_min_years), "experience_max_years": _num(job.experience_max_years),
            "work_mode": analysis.get("work_mode") or ("remote" if job.is_remote else None),
            "degree_required": analysis.get("degree_required"), "skills": skills, "match": self.serialize_match(m),
            "resumes": resumes,
        }

    # ------------------------------------------------------------------ writes
    def triage(self, job_id: uuid.UUID, status: str, ip: str | None) -> Job:
        job = self.get(job_id)
        if job.status not in TRIAGE_FROM:
            raise ValidationFailedError("This job is already in your application pipeline. Change its status from the tracker.")
        if status == "discovered":
            m = self.match_for(job)
            status = "recommended" if m and float(m.overall_score) >= self.thresholds[1] else "discovered"
        job.status = status
        self._audit("job.triage", job.id, ip, status=status)
        return job

    def delete(self, job_id: uuid.UUID, ip: str | None) -> None:
        job = self.get(job_id)
        self._audit("job.delete", job.id, ip, title=job.title, company=job.company_name)
        self.db.delete(job)

    def import_job(self, *, mode: str, url: str | None, title: str | None, company: str | None, location: str | None,
                   description: str | None, ip: str | None,
                   fetch_page: Callable[[str], PageJob] | None = None) -> dict:
        if mode == "url":
            assert url is not None
            try:
                page = (fetch_page or import_page)(url)
            except ImportBlocked as exc:
                raise ValidationFailedError(str(exc)) from exc
            title = title or page.title
            company = company or page.company
            if not title or not company:
                raise ValidationFailedError(
                    "Couldn't read the title and company from that page. Paste the description instead, with title and company.")
            job, created = self.ingest(
                source_key="company_portal", title=title, company=company, location=location or page.location, url=page.url,
                description=description or page.description, is_remote=page.is_remote, posted_at=_parse_dt(page.posted_at),
                metadata={"imported_from": "url", "employment_type": page.employment_type},
            )
        else:
            assert title and company and description
            source_key = jobtext.detect_source(url) if url else None
            job, created = self.ingest(
                source_key=source_key if source_key in ("linkedin", "naukri", "indeed", "foundit") else "manual",
                title=title, company=company, location=location, url=url, description=description,
                metadata={"imported_from": "text"},
            )
        self._audit("job.import", job.id, ip, mode=mode, created=created)
        return {
            "job_id": job.id, "created": created, "duplicate_of": None if created else job.id,
            "message": "Job imported and scored." if created else "You already have this job. Opened the existing one.",
        }


def _parse_dt(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        try:
            dt = datetime.combine(date.fromisoformat(value[:10]), datetime.min.time())
        except ValueError:
            return None
    return dt if dt.tzinfo else dt.replace(tzinfo=UTC)
