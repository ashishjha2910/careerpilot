from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy.orm import Session

from app.database.models import AuditLog

# Human-readable titles for the activity feed / notification center.
ACTION_TITLES = {
    "auth.register": "Account created",
    "auth.login": "Signed in",
    "auth.login_failed": "Failed sign-in attempt",
    "auth.logout": "Signed out",
    "profile.update": "Profile details updated",
    "profile.section_create": "Profile entry added",
    "profile.section_update": "Profile entry updated",
    "profile.section_delete": "Profile entry removed",
    "profile.skill_upsert": "Skill saved",
    "profile.skill_delete": "Skill removed",
    "dev.sample_data_loaded": "Sample data loaded",
    "dev.sample_data_cleared": "Sample data cleared",
    "career_goal.create": "Career goal created",
    "career_goal.update": "Career goal updated",
    "career_goal.skills": "Career goal skills updated",
    "career_goal.primary": "Primary career goal changed",
    "career_goal.delete": "Career goal deleted",
    "roadmap.create": "Roadmap drafted",
    "roadmap.update": "Roadmap settings updated",
    "roadmap.activate": "Roadmap approved and activated",
    "roadmap.pause": "Roadmap paused",
    "roadmap.resume": "Roadmap resumed",
    "roadmap.complete": "Roadmap completed",
    "roadmap.archive": "Roadmap archived",
    "roadmap.reopen": "Roadmap reopened",
    "roadmap.delete": "Roadmap deleted",
    "roadmap.task_create": "Custom task added",
    "roadmap.task_delete": "Task removed",
    "roadmap.task_status": "Task status updated",
    "study.log": "Study time logged",
    "study.delete": "Study session removed",
    "resource.create": "Resource saved",
    "resource.update": "Resource updated",
    "resource.delete": "Resource removed",
    "data.export": "Data exported",
    "project.create": "Project added",
    "project.update": "Project updated",
    "project.delete": "Project deleted",
    "certification.create": "Certification added",
    "certification.update": "Certification updated",
    "certification.delete": "Certification deleted",
    "certification.verify": "Certification marked as verified",
    "certification.unverify": "Certification marked as unverified",
    "interview.session_start": "Interview practice started",
    "interview.session_submit": "Interview practice finished",
    "interview.session_expire": "Timed assessment ended (time limit)",
    "interview.session_abandon": "Interview practice abandoned",
    "interview.bookmark_add": "Interview question bookmarked",
    "interview.bookmark_remove": "Interview bookmark removed",
    "job.import": "Job imported",
    "job.triage": "Job status changed",
    "job.delete": "Job deleted",
    "job.rescore": "Job matches recalculated",
    "gmail.connect_start": "Gmail connection started",
    "gmail.connect": "Gmail connected (read-only)",
    "gmail.connect_denied": "Gmail connection cancelled",
    "gmail.connect_failed": "Gmail connection failed",
    "gmail.disconnect": "Gmail disconnected",
    "gmail.sync": "Gmail job alerts synced",
    "resume.generate": "Resume generated",
    "resume.update": "Resume edited",
    "resume.delete": "Resume deleted",
    "resume.export": "Resume exported",
    "resume.ai_suggest": "AI summary suggestion requested",
    "application.prepare": "Application prepared for approval",
    "application.resume": "Application resume changed",
    "application.approve": "Application approved by you",
    "application.send_back": "Application sent back",
    "application.applied": "Application marked as applied",
    "application.status": "Application status updated",
    "application.event": "Application timeline updated",
}


def record(
    db: Session,
    action: str,
    *,
    user_id: uuid.UUID | None,
    entity_type: str | None = None,
    entity_id: uuid.UUID | None = None,
    ip_address: str | None = None,
    user_agent: str | None = None,
    details: dict[str, Any] | None = None,
) -> AuditLog:
    entry = AuditLog(
        user_id=user_id,
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        ip_address=ip_address,
        user_agent=(user_agent or "")[:500] or None,
        details=details or {},
    )
    db.add(entry)
    db.flush()
    return entry
