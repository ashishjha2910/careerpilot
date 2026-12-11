from __future__ import annotations

import uuid

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.database.models import (
    CareerGoal,
    Certification,
    InterviewQuestion,
    Job,
    LearningPath,
    LearningResource,
    ProfileSkill,
    Project,
    Skill,
    UserProfile,
)

# Pages the global search can jump to.
PAGES = [
    ("overview", "Overview", "/"),
    ("goals", "Career Goals", "/goals"),
    ("roadmaps", "Learning Roadmap", "/roadmaps"),
    ("hub", "Learning Hub", "/learning-hub"),
    ("skills", "Skills Assessment", "/skills"),
    ("projects", "Projects & Certifications", "/projects"),
    ("interview", "Interview Preparation", "/interview"),
    ("jobs", "JobPilot AI", "/jobs"),
    ("tracker", "Application Tracker", "/tracker"),
    ("analytics", "Analytics", "/analytics"),
    ("profile", "My profile", "/profile"),
    ("integrations", "Integrations", "/integrations"),
    ("settings", "Settings", "/settings"),
]


def _like(q: str) -> str:
    escaped = q.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"


def global_search(db: Session, user_id: uuid.UUID, query: str, limit: int = 8) -> list[dict]:
    q = query.strip()
    if not q:
        return []
    results: list[dict] = []
    ql = q.lower()
    for key, title, url in PAGES:
        if ql in title.lower():
            results.append({"type": "page", "id": key, "title": title, "subtitle": "Go to page", "url": url})

    pattern = _like(q)
    jobs = db.execute(
        select(Job.id, Job.title, Job.company_name, Job.location)
        .where(Job.user_id == user_id, or_(Job.title.ilike(pattern), Job.company_name.ilike(pattern)))
        .order_by(Job.discovered_at.desc()).limit(limit)
    )
    for j in jobs:
        subtitle = j.company_name + (f" · {j.location}" if j.location else "")
        results.append({"type": "job", "id": str(j.id), "title": j.title, "subtitle": subtitle, "url": f"/jobs/{j.id}"})

    skills = db.execute(
        select(ProfileSkill.id, Skill.name, ProfileSkill.proficiency)
        .join(Skill, Skill.id == ProfileSkill.skill_id)
        .join(UserProfile, UserProfile.id == ProfileSkill.profile_id)
        .where(UserProfile.user_id == user_id, Skill.name.ilike(pattern))
        .limit(limit)
    )
    for s in skills:
        results.append({"type": "skill", "id": str(s.id), "title": s.name,
                        "subtitle": f"Your skill · {s.proficiency.replace('_', ' ')}", "url": "/profile?tab=skills"})
    for g in db.execute(select(CareerGoal.id, CareerGoal.title, CareerGoal.status)
                        .where(CareerGoal.user_id == user_id, CareerGoal.title.ilike(pattern)).limit(limit)):
        results.append({"type": "goal", "id": str(g.id), "title": g.title, "subtitle": f"Career goal · {g.status}", "url": f"/goals?goal={g.id}"})
    for p in db.execute(select(LearningPath.id, LearningPath.title, LearningPath.status)
                        .where(LearningPath.user_id == user_id, LearningPath.title.ilike(pattern)).limit(limit)):
        results.append({"type": "roadmap", "id": str(p.id), "title": p.title, "subtitle": f"Roadmap · {p.status}", "url": f"/roadmaps/{p.id}"})
    for r in db.execute(select(LearningResource.id, LearningResource.title, LearningResource.provider)
                        .where(LearningResource.user_id == user_id, or_(LearningResource.title.ilike(pattern), LearningResource.topic.ilike(pattern)))
                        .limit(limit)):
        results.append({"type": "resource", "id": str(r.id), "title": r.title, "subtitle": r.provider or "Resource",
                        "url": f"/learning-hub?resource={r.id}"})
    for pr in db.execute(select(Project.id, Project.name, Project.status).join(UserProfile, UserProfile.id == Project.profile_id)
                         .where(UserProfile.user_id == user_id, or_(Project.name.ilike(pattern),
                                                                    func.array_to_string(Project.technologies, " ").ilike(pattern)))
                         .limit(limit)):
        results.append({"type": "project", "id": str(pr.id), "title": pr.name, "subtitle": f"Project · {pr.status.replace('_', ' ')}",
                        "url": f"/projects?project={pr.id}"})
    for c in db.execute(select(Certification.id, Certification.name, Certification.issuer)
                        .join(UserProfile, UserProfile.id == Certification.profile_id)
                        .where(UserProfile.user_id == user_id, or_(Certification.name.ilike(pattern), Certification.issuer.ilike(pattern)))
                        .limit(limit)):
        results.append({"type": "certification", "id": str(c.id), "title": c.name, "subtitle": c.issuer or "Certification",
                        "url": f"/projects?tab=certifications&certification={c.id}"})
    # Shared interview catalogue (no answers in the hit; the question page shows them).
    for iq in db.execute(select(InterviewQuestion.id, InterviewQuestion.question, InterviewQuestion.topic)
                         .where(InterviewQuestion.is_active.is_(True),
                                or_(InterviewQuestion.question.ilike(pattern), InterviewQuestion.topic.ilike(pattern)))
                         .order_by(InterviewQuestion.topic).limit(limit)):
        results.append({"type": "interview_question", "id": str(iq.id), "title": iq.question[:140], "subtitle": f"Interview question · {iq.topic}",
                        "url": f"/interview/questions/{iq.id}"})
    return results[: limit * 3]
