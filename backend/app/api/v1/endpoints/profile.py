# No `from __future__ import annotations` here: the section routes are built in a closure and
# FastAPI must see the real schema classes, not unresolvable string annotations.
import uuid

from fastapi import APIRouter, Query, status

from app.api.deps import DB, Client, Current
from app.repositories.profiles import SkillRepository
from app.schemas.profile import (
    AchievementIn,
    AchievementOut,
    CertificationIn,
    CertificationOut,
    EducationIn,
    EducationOut,
    ExperienceIn,
    ExperienceOut,
    ProfileOut,
    ProfileSkillIn,
    ProfileSkillOut,
    ProfileUpdate,
    ProjectIn,
    ProjectOut,
    SkillOut,
)
from app.services.profile import ProfileService, serialize_profile, serialize_profile_skill

router = APIRouter(prefix="/profile", tags=["profile"])


@router.get("", response_model=ProfileOut, summary="Get the master profile")
def get_profile(current: Current, db: DB):
    profile = ProfileService(db, current.user).get()
    db.commit()
    return serialize_profile(profile)


@router.put("", response_model=ProfileOut, summary="Update core profile fields")
def update_profile(body: ProfileUpdate, current: Current, db: DB, client: Client):
    profile = ProfileService(db, current.user).update(body, client.ip)
    db.commit()
    return serialize_profile(profile)


# --- Sections: one explicit set of routes per section so OpenAPI documents real schemas. ---
def _register_section(name: str, in_schema, out_schema) -> None:
    def create(body: in_schema, current: Current, db: DB, client: Client):  # type: ignore[valid-type]
        item = ProfileService(db, current.user).add_item(name, body.model_dump(), client.ip)
        db.commit()
        return item

    def update(item_id: uuid.UUID, body: in_schema, current: Current, db: DB, client: Client):  # type: ignore[valid-type]
        item = ProfileService(db, current.user).update_item(name, item_id, body.model_dump(), client.ip)
        db.commit()
        return item

    def delete(item_id: uuid.UUID, current: Current, db: DB, client: Client):
        ProfileService(db, current.user).delete_item(name, item_id, client.ip)
        db.commit()

    label = name.rstrip("s") if name != "education" else "education entry"
    router.add_api_route(f"/{name}", create, methods=["POST"], response_model=out_schema,
                         status_code=status.HTTP_201_CREATED, summary=f"Add {label}", name=f"create_{name}")
    router.add_api_route(f"/{name}/{{item_id}}", update, methods=["PUT"], response_model=out_schema,
                         summary=f"Update {label}", name=f"update_{name}")
    router.add_api_route(f"/{name}/{{item_id}}", delete, methods=["DELETE"], status_code=status.HTTP_204_NO_CONTENT,
                         summary=f"Delete {label}", name=f"delete_{name}")


_register_section("education", EducationIn, EducationOut)
_register_section("experience", ExperienceIn, ExperienceOut)
_register_section("projects", ProjectIn, ProjectOut)
_register_section("certifications", CertificationIn, CertificationOut)
_register_section("achievements", AchievementIn, AchievementOut)


# --- Skills ---
@router.post("/skills", response_model=ProfileSkillOut, status_code=status.HTTP_201_CREATED, summary="Add a skill")
def add_skill(body: ProfileSkillIn, current: Current, db: DB, client: Client):
    ps = ProfileService(db, current.user).add_skill(body, client.ip)
    db.commit()
    return serialize_profile_skill(ps)


@router.put("/skills/{profile_skill_id}", response_model=ProfileSkillOut, summary="Update a skill")
def update_skill(profile_skill_id: uuid.UUID, body: ProfileSkillIn, current: Current, db: DB, client: Client):
    ps = ProfileService(db, current.user).update_skill(profile_skill_id, body, client.ip)
    db.commit()
    return serialize_profile_skill(ps)


@router.delete("/skills/{profile_skill_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Remove a skill")
def delete_skill(profile_skill_id: uuid.UUID, current: Current, db: DB, client: Client):
    ProfileService(db, current.user).delete_skill(profile_skill_id, client.ip)
    db.commit()


skills_router = APIRouter(prefix="/skills", tags=["skills"])


@skills_router.get("", response_model=list[SkillOut], summary="Search the skills catalogue (autocomplete)")
def search_skills(current: Current, db: DB, q: str = Query("", max_length=120), limit: int = Query(20, ge=1, le=50)):
    if not q.strip():
        return []
    return SkillRepository(db).search(q, limit)

