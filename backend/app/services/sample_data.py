"""Development-only sample data. Every row is flagged is_sample=TRUE, the UI labels it "Sample",
and it can be removed in one action. Company names are fictional.
"""

from __future__ import annotations

import random
import uuid
from datetime import UTC, datetime, timedelta
from decimal import Decimal

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.database.models import Application, ApplicationEvent, Job, JobMatch, JobSource, Resume, UserProfile

ROLES = [
    ("DevOps Engineer", ["Linux", "Docker", "Kubernetes", "CI/CD", "Python"]),
    ("Cloud Infrastructure Engineer", ["AWS", "Terraform", "Linux", "Networking"]),
    ("Network Security Engineer", ["Firewalls", "WAF", "DNS", "Linux"]),
    ("CDN Operations Engineer", ["CDN", "Akamai", "DNS", "HTTP", "Python"]),
    ("Site Reliability Engineer", ["Linux", "Python", "Prometheus", "Kubernetes"]),
    ("Backend Developer (Python)", ["Python", "FastAPI", "SQL", "Docker"]),
    ("Java Backend Developer", ["Java", "Spring Boot", "MySQL", "REST APIs"]),
    ("Security Operations Analyst", ["SIEM", "Incident Response", "Linux", "Networking"]),
    ("Automation Engineer", ["Python", "Bash", "Ansible", "Git"]),
    ("Full Stack Developer", ["React", "FastAPI", "PostgreSQL", "TypeScript"]),
]
COMPANIES = ["Northwind Cloud", "Acme Edge Networks", "Bluepeak Systems", "Orbitra Labs", "Cobalt Data",
             "Lumen Grid", "Kestrel Security", "Tandem Infra", "Vertex Fintech", "Harbor Analytics"]
LOCATIONS = ["Bengaluru", "Noida", "Gurugram", "Hyderabad", "Pune", "Remote (India)", "Mumbai"]
SOURCES = ["naukri", "linkedin", "indeed", "foundit", "company_portal", "manual"]


def _recommendation(score: float, s: Settings) -> str:
    if score >= s.match_strong_threshold:
        return "strong_match"
    if score >= s.match_review_threshold:
        return "worth_reviewing"
    if score >= s.match_possible_threshold:
        return "possible"
    return "low_priority"


def load_sample_data(db: Session, settings: Settings, user_id: uuid.UUID, count: int = 28, seed: int = 7) -> int:
    rng = random.Random(seed)
    profile_id = db.scalar(select(UserProfile.id).where(UserProfile.user_id == user_id))
    sources = {s.key: s.id for s in db.scalars(select(JobSource))}
    now = datetime.now(UTC)
    weights = {"skills": 0.5, "experience": 0.2, "location": 0.15, "eligibility": 0.15}
    created = 0

    for i in range(count):
        title, skills = rng.choice(ROLES)
        company = rng.choice(COMPANIES)
        discovered = now - timedelta(days=rng.randint(0, 27), hours=rng.randint(0, 23))
        job = Job(
            user_id=user_id,
            source_id=sources[rng.choice(SOURCES)],
            external_id=f"sample-{seed}-{i}",
            canonical_url=f"https://example.com/sample-jobs/{seed}-{i}",
            application_url=f"https://example.com/sample-jobs/{seed}-{i}/apply",
            title=title,
            company_name=company,
            location=rng.choice(LOCATIONS),
            experience_min_years=Decimal(rng.choice([0, 0, 1, 1, 2])),
            experience_max_years=Decimal(rng.choice([2, 3, 4])),
            experience_text="0-3 years",
            salary_text=rng.choice([None, "₹6–10 LPA", "₹8–14 LPA", "Not disclosed"]),
            description_text=f"[Sample data] {title} at {company}. Required: {', '.join(skills)}.",
            description_status="available",
            discovered_at=discovered,
            status="discovered",
            is_sample=True,
        )
        db.add(job)
        db.flush()
        created += 1

        if profile_id is not None and rng.random() < 0.85:
            parts = {k: round(rng.uniform(35, 100), 2) for k in ("skill", "experience", "location", "eligibility")}
            overall = round(parts["skill"] * 0.5 + parts["experience"] * 0.2 + parts["location"] * 0.15 + parts["eligibility"] * 0.15, 2)
            db.add(JobMatch(
                job_id=job.id, profile_id=profile_id, overall_score=Decimal(str(overall)),
                skill_score=Decimal(str(parts["skill"])), experience_score=Decimal(str(parts["experience"])),
                location_score=Decimal(str(parts["location"])), eligibility_score=Decimal(str(parts["eligibility"])),
                weights=weights, recommendation=_recommendation(overall, settings),
                matched_skills=[{"name": s, "requirement": "mandatory", "level": "practical_exposure"} for s in skills[:2]],
                missing_skills=[{"name": s, "requirement": "mandatory", "level": None} for s in skills[2:3]],
                explanation="[Sample data] Randomly generated score for UI development.", model_name="sample",
            ))
            job.status = "recommended" if overall >= settings.match_review_threshold else "discovered"

            if overall >= settings.match_review_threshold and rng.random() < 0.7:
                resume = Resume(user_id=user_id, job_id=job.id, title=f"{title} — {company}", is_sample=True,
                                content={"note": "sample"}, created_at=discovered + timedelta(hours=2))
                db.add(resume)
                db.flush()
                status = rng.choice(["awaiting_approval", "awaiting_approval", "applied", "applied", "interview", "rejected", "on_hold"])
                applied_at = discovered + timedelta(days=rng.randint(0, 3)) if status in ("applied", "interview", "rejected") else None
                app = Application(user_id=user_id, job_id=job.id, resume_id=resume.id, status=status,
                                  applied_at=min(applied_at, now) if applied_at else None,
                                  approved_at=applied_at, is_sample=True)
                db.add(app)
                db.flush()
                job.status = status
                if status == "interview":
                    db.add(ApplicationEvent(application_id=app.id, event_type="interview_scheduled",
                                            scheduled_for=now + timedelta(days=rng.randint(1, 10)),
                                            note="[Sample data] Technical round"))
    return created


def clear_sample_data(db: Session, user_id: uuid.UUID) -> int:
    db.execute(delete(Application).where(Application.user_id == user_id, Application.is_sample.is_(True)))
    db.execute(delete(Resume).where(Resume.user_id == user_id, Resume.is_sample.is_(True)))
    result = db.execute(delete(Job).where(Job.user_id == user_id, Job.is_sample.is_(True)))
    return result.rowcount or 0
