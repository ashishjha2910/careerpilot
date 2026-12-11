"""Resume Studio (Step 7).

- A resume is generated only from the user's own profile (app.core.resume_builder): verified and practical skills,
  real experience, projects and current certifications. Learning-level skills are never listed as skills.
- Edits can reorder, hide or reword what's there, but can't add a skill that isn't on the profile at practical level
  or better, and can't add experience entries or projects.
- Exports are written under STORAGE_DIR/resumes/<user id>/ and stored as relative paths. Downloads are
  ownership-checked and never reveal the path.
- The optional AI summary is a suggestion only: it needs explicit consent per request, is never saved automatically,
  and is unavailable unless an LLM is configured.
"""

from __future__ import annotations

import re
import uuid
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core import resume_builder
from app.core.config import Settings
from app.core.errors import NotFoundError, ValidationFailedError
from app.core.text import normalize_skill_name
from app.database.models import Job, Resume, Skill, User
from app.integrations.llm import LLMClient, LLMError
from app.schemas.jobpilot import ResumeEdit
from app.services import audit
from app.services.profile import ProfileService

RESUME_DIR = "resumes"
FORMATS = {"docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document", "pdf": "application/pdf"}


def _safe_filename(title: str, version: int, ext: str) -> str:
    stem = re.sub(r"[^A-Za-z0-9._ -]+", "", title).strip().replace(" ", "_")[:80] or "resume"
    return f"{stem}_v{version}.{ext}"


class ResumeService:
    def __init__(self, db: Session, user: User, settings: Settings):
        self.db = db
        self.user = user
        self.settings = settings
        self.tz = ZoneInfo(settings.app_timezone)
        self._levels: dict[str, str] | None = None

    def today(self) -> date:
        return datetime.now(self.tz).date()

    def _audit(self, action: str, rid: uuid.UUID | None, ip: str | None, **details) -> None:
        audit.record(self.db, action, user_id=self.user.id, entity_type="resume", entity_id=rid, ip_address=ip,
                     details=details or None)

    # ------------------------------------------------------------------ profile → builder input
    def _profile_dict(self) -> dict:
        p = ProfileService(self.db, self.user).get()
        return {
            "header": {"name": p.full_name, "email": p.email, "phone": p.phone, "location": p.location, "headline": p.headline},
            "summary": p.summary,
            "skills": [{"name": ps.skill.name, "level": ps.proficiency} for ps in p.skills],
            "experience": [{"company": e.company, "title": e.title, "location": e.location, "employment_type": e.employment_type,
                            "start_date": e.start_date, "end_date": e.end_date, "is_current": e.is_current,
                            "description": e.description, "highlights": list(e.highlights or [])} for e in p.experience],
            "projects": [{"name": pr.name, "description": pr.description, "technologies": list(pr.technologies or []),
                          "skills": [s.name for s in pr.skills], "outcomes": list(pr.outcomes or []),
                          "highlights": list(pr.highlights or []), "url": pr.url, "is_featured": pr.is_featured}
                         for pr in p.projects],
            "certifications": [{"name": c.name, "issuer": c.issuer, "issue_date": c.issue_date, "expiry_date": c.expiry_date,
                                "credential_url": c.credential_url} for c in p.certifications],
            "education": [{"institution": e.institution, "degree": e.degree, "field_of_study": e.field_of_study,
                           "start_date": e.start_date, "end_date": e.end_date, "grade": e.grade} for e in p.education],
        }

    def profile_levels(self) -> dict[str, str]:
        """normalized skill name (and aliases) -> proficiency."""
        if self._levels is None:
            levels: dict[str, str] = {}
            for ps in ProfileService(self.db, self.user).get().skills:
                for key in (ps.skill.normalized_name, *(ps.skill.aliases or [])):
                    levels[key.lower()] = ps.proficiency
            self._levels = levels
        return self._levels

    def _job(self, job_id: uuid.UUID) -> Job:
        job = self.db.scalar(select(Job).where(Job.id == job_id, Job.user_id == self.user.id))
        if job is None:
            raise NotFoundError("Job not found.")
        return job

    def _job_skills(self, job: Job | None) -> list[dict]:
        if job is None:
            return []
        out = []
        for js in job.skills:
            skill = self.db.get(Skill, js.skill_id) if js.skill_id else None
            out.append({"name": skill.name if skill else js.raw_name, "requirement": js.requirement_type})
        return out

    # ------------------------------------------------------------------ reads
    def get(self, resume_id: uuid.UUID) -> Resume:
        r = self.db.scalar(select(Resume).where(Resume.id == resume_id, Resume.user_id == self.user.id, Resume.kind == "resume"))
        if r is None:
            raise NotFoundError("Resume not found.")
        return r

    def ats(self, r: Resume) -> dict | None:
        if r.job is None:
            return None
        return resume_builder.ats_report(r.content or {}, self._job_skills(r.job), self.profile_levels())

    def _item(self, r: Resume, ats: dict | None) -> dict:
        return {
            "id": r.id, "title": r.title, "version": r.version, "job_id": r.job_id,
            "job_title": r.job.title if r.job else None, "company_name": r.job.company_name if r.job else None,
            "ats_coverage": ats["coverage"] if ats else None, "has_docx": bool(r.docx_path), "has_pdf": bool(r.pdf_path),
            "created_at": r.created_at, "updated_at": r.updated_at,
        }

    def serialize(self, r: Resume) -> dict:
        ats = self.ats(r)
        return {**self._item(r, ats), "content": r.content or {}, "ats": ats}

    def list_resumes(self, job_id: uuid.UUID | None = None) -> list[dict]:
        stmt = select(Resume).where(Resume.user_id == self.user.id, Resume.kind == "resume")
        if job_id:
            stmt = stmt.where(Resume.job_id == job_id)
        return [self._item(r, self.ats(r)) for r in self.db.scalars(stmt.order_by(Resume.updated_at.desc()).limit(200))]

    # ------------------------------------------------------------------ writes
    def generate(self, job_id: uuid.UUID | None, title: str | None, ip: str | None) -> Resume:
        job = self._job(job_id) if job_id else None
        job_skills = self._job_skills(job)
        job_input = {"id": job.id, "title": job.title, "company": job.company_name,
                     "keywords": [s["name"] for s in job_skills]} if job else None
        content = resume_builder.build_content(self._profile_dict(), job_input, self.today())
        if not content["experience"] and not content["projects"] and not content["skills"]:
            raise ValidationFailedError("Your profile has no experience, projects or practical skills yet. Add them in Profile first.")
        version_q = select(func.max(Resume.version)).where(Resume.user_id == self.user.id, Resume.kind == "resume")
        version_q = version_q.where(Resume.job_id == job.id) if job else version_q.where(Resume.job_id.is_(None))
        version = (self.db.scalar(version_q) or 0) + 1
        default_title = f"{job.title} — {job.company_name}" if job else "General resume"
        r = Resume(user_id=self.user.id, job_id=job.id if job else None, kind="resume", version=version,
                   title=(title or default_title)[:300], content=content)
        self.db.add(r)
        self.db.flush()
        if job and job.status in ("discovered", "recommended", "saved"):
            job.status = "resume_ready"
        self._audit("resume.generate", r.id, ip, job_id=str(job.id) if job else None, version=version)
        return r

    def update(self, resume_id: uuid.UUID, data: ResumeEdit, ip: str | None) -> Resume:
        r = self.get(resume_id)
        content = dict(r.content or {})
        if data.title is not None:
            r.title = data.title
        if data.summary is not None:
            content["summary"] = data.summary.strip()
        if data.skills is not None:
            levels = self.profile_levels()
            chosen, seen = [], set()
            for name in data.skills:
                key = normalize_skill_name(name)
                level = levels.get(key)
                if level not in resume_builder.RESUME_LEVELS:
                    raise ValidationFailedError(
                        f"\"{name}\" isn't on your profile at practical level or better, so it can't go on a resume. "
                        "Update the skill in Profile if you really have that experience.")
                if key not in seen:
                    seen.add(key)
                    chosen.append({"name": name, "level": level})
            content["skills"] = chosen
        if data.experience_bullets is not None:
            exp = [dict(e) for e in content.get("experience", [])]
            for idx, bullets in data.experience_bullets.items():
                if not 0 <= idx < len(exp):
                    raise ValidationFailedError("That experience entry doesn't exist on this resume.")
                exp[idx]["bullets"] = [b for b in bullets if b][:12]
            content["experience"] = exp
        if data.project_order is not None:
            by_name = {p["name"]: p for p in content.get("projects", [])}
            unknown = [n for n in data.project_order if n not in by_name]
            if unknown:
                raise ValidationFailedError("Projects can only be reordered or hidden, not added. Add new projects in Portfolio.")
            content["projects"] = [by_name[n] for n in data.project_order]
        content["edited"] = True
        r.content = content
        # Edited content invalidates earlier exports.
        self._remove_files(r)
        self.db.flush()
        self._audit("resume.update", r.id, ip)
        return r

    def delete(self, resume_id: uuid.UUID, ip: str | None) -> None:
        r = self.get(resume_id)
        self._remove_files(r)
        self._audit("resume.delete", r.id, ip, title=r.title)
        self.db.delete(r)

    # ------------------------------------------------------------------ files
    @property
    def _root(self) -> Path:
        return Path(self.settings.storage_dir).resolve()

    def _abs(self, rel: str) -> Path | None:
        path = (self._root / rel).resolve()
        return path if path.is_relative_to(self._root) else None

    def _remove_files(self, r: Resume) -> None:
        for rel in (r.docx_path, r.pdf_path):
            path = self._abs(rel) if rel else None
            if path and path.is_file():
                path.unlink(missing_ok=True)
        r.docx_path = r.pdf_path = None

    def export(self, resume_id: uuid.UUID, fmt: str, ip: str | None) -> tuple[Path, str, str]:
        """Render (if needed) and return (absolute path, download filename, media type)."""
        if fmt not in FORMATS:
            raise ValidationFailedError("Choose docx or pdf.")
        r = self.get(resume_id)
        rel_attr = "docx_path" if fmt == "docx" else "pdf_path"
        rel = getattr(r, rel_attr)
        path = self._abs(rel) if rel else None
        if path is None or not path.is_file():
            rel = f"{RESUME_DIR}/{self.user.id}/{r.id}-v{r.version}.{fmt}"
            path = self._abs(rel)
            assert path is not None
            path.parent.mkdir(parents=True, exist_ok=True)
            try:
                (resume_builder.render_docx if fmt == "docx" else resume_builder.render_pdf)(r.content or {}, str(path))
            except ImportError as exc:
                raise ValidationFailedError(f"{fmt.upper()} export needs a library that isn't installed in this environment.") from exc
            setattr(r, rel_attr, rel)
            self.db.flush()
            self._audit("resume.export", r.id, ip, format=fmt)
        return path, _safe_filename(r.title, r.version, fmt), FORMATS[fmt]

    # ------------------------------------------------------------------ optional AI
    def ai_summary(self, resume_id: uuid.UUID, ip: str | None, client: LLMClient | None = None) -> dict:
        s = self.settings
        if not s.llm_configured:
            raise ValidationFailedError("AI suggestions are off. Set LLM_PROVIDER, LLM_API_KEY and LLM_MODEL in .env to enable them.")
        r = self.get(resume_id)
        content = r.content or {}
        facts = "\n".join([
            f"Headline: {content.get('header', {}).get('headline') or ''}",
            f"Current summary: {content.get('summary') or ''}",
            "Skills (practical or verified): " + ", ".join(sk["name"] for sk in content.get("skills", [])),
            *(f"Role: {e['title']} at {e['company']} ({e.get('start')} – {e.get('end')}): " + "; ".join(e.get("bullets", [])[:4])
              for e in content.get("experience", [])),
            *(f"Project: {p['name']}: {p.get('description') or ''}" for p in content.get("projects", [])),
        ])
        job_text = ((r.job.title + "\n" + (r.job.description_text or "")) if r.job else "")[:6000]
        llm = client or LLMClient(s.llm_provider, s.llm_api_key, s.llm_model)
        try:
            suggestion = llm.suggest_summary(facts, job_text)
        except LLMError as exc:
            raise ValidationFailedError(str(exc)) from exc
        self._audit("resume.ai_suggest", r.id, ip, provider=s.llm_provider)
        return {"suggestion": suggestion.strip()[:2000], "provider": s.llm_provider,
                "note": "Suggestion only. Check every claim against your experience before using it; nothing was saved."}
