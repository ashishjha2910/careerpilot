"""Skill gap engine: pure and explainable.

Current levels come ONLY from the user's own profile_skills. Nothing here assigns, infers or
promotes a proficiency. Market demand comes from skills extracted from jobs the user collected.
"""

from __future__ import annotations

from collections.abc import Hashable, Iterable, Mapping
from dataclasses import dataclass, field

LEVELS = {"none": 0, "learning": 1, "practical_exposure": 2, "verified": 3}
LEVEL_LABELS = {"none": "Not in profile", "learning": "Learning", "practical_exposure": "Practical exposure", "verified": "Verified"}
SEVERITY = {0: "met", 1: "low", 2: "medium", 3: "high"}

# Weights of the priority score (0–100). Kept here so they are documented and testable.
W_GAP = 45
W_GOAL = 20
W_DEMAND = 20
W_DEPENDENCY = 15
OPTIONAL_FACTOR = 0.5
DEMAND_SATURATION = 10  # job postings at which demand counts as "maximal"


@dataclass(frozen=True)
class Requirement:
    skill_id: Hashable
    skill_name: str
    required_level: str
    importance: str  # required | optional
    goal_id: Hashable
    goal_title: str
    goal_priority: int  # 1 (highest) .. 5


@dataclass
class GapRow:
    skill_id: Hashable
    skill_name: str
    current_level: str
    required_level: str
    importance: str
    gap: int
    severity: str
    priority_score: int
    demand_jobs: int
    goals: list[str] = field(default_factory=list)
    reasons: list[str] = field(default_factory=list)


def _goal_factor(priority: int) -> float:
    p = min(max(priority, 1), 5)
    return (6 - p) / 5  # 1 -> 1.0, 5 -> 0.2


def analyze(
    requirements: Iterable[Requirement],
    profile_levels: Mapping[Hashable, str],
    demand: Mapping[Hashable, int] | None = None,
    dependency_rank: Mapping[Hashable, float] | None = None,
) -> list[GapRow]:
    """Merge requirements per skill (highest required level wins; 'required' beats 'optional')
    and score every gap. `dependency_rank` is 0..1 (1 = appears in the earliest roadmap phase,
    so it is foundational for later material)."""
    demand = demand or {}
    dependency_rank = dependency_rank or {}
    merged: dict[Hashable, dict] = {}
    for r in requirements:
        if r.required_level not in LEVELS or r.required_level == "none":
            raise ValueError(f"Invalid required level: {r.required_level}")
        m = merged.setdefault(r.skill_id, {"name": r.skill_name, "level": "learning", "importance": "optional",
                                           "goal_priority": 5, "goals": []})
        if LEVELS[r.required_level] > LEVELS[m["level"]]:
            m["level"] = r.required_level
        if r.importance == "required":
            m["importance"] = "required"
        m["goal_priority"] = min(m["goal_priority"], r.goal_priority)
        if r.goal_title not in m["goals"]:
            m["goals"].append(r.goal_title)

    rows: list[GapRow] = []
    for skill_id, m in merged.items():
        current = profile_levels.get(skill_id, "none")
        if current not in LEVELS:
            current = "none"
        gap = max(0, LEVELS[m["level"]] - LEVELS[current])
        jobs = int(demand.get(skill_id, 0))
        reasons: list[str] = []
        score = 0.0
        if gap:
            importance_w = 1.0 if m["importance"] == "required" else OPTIONAL_FACTOR
            gap_part = W_GAP * (gap / 3) * importance_w
            goal_part = W_GOAL * _goal_factor(m["goal_priority"])
            demand_part = W_DEMAND * min(jobs, DEMAND_SATURATION) / DEMAND_SATURATION
            dep = max(0.0, min(1.0, float(dependency_rank.get(skill_id, 0.0))))
            dep_part = W_DEPENDENCY * dep
            score = gap_part + goal_part + demand_part + dep_part
            reasons.append(
                f"{LEVEL_LABELS[current]} → needs {LEVEL_LABELS[m['level']]} ({SEVERITY[gap]} gap, "
                f"{'required' if m['importance'] == 'required' else 'optional'}): +{gap_part:.0f}"
            )
            reasons.append(f"Goal priority {m['goal_priority']}: +{goal_part:.0f}")
            if jobs:
                reasons.append(f"Asked for in {jobs} collected job{'s' if jobs != 1 else ''}: +{demand_part:.0f}")
            if dep_part:
                reasons.append(f"Foundational (early in your roadmap): +{dep_part:.0f}")
        else:
            reasons.append(f"Your profile level ({LEVEL_LABELS[current]}) meets the target.")
        rows.append(GapRow(
            skill_id=skill_id, skill_name=m["name"], current_level=current, required_level=m["level"],
            importance=m["importance"], gap=gap, severity=SEVERITY[gap], priority_score=round(score),
            demand_jobs=jobs, goals=m["goals"], reasons=reasons,
        ))
    rows.sort(key=lambda r: (-r.priority_score, -r.gap, r.skill_name.lower()))
    return rows


def coverage(rows: Iterable[GapRow]) -> dict[str, int]:
    """Share of *required* skills already at the target level. A skills-coverage figure only,
    never a prediction of being hired."""
    req = [r for r in rows if r.importance == "required"]
    met = sum(1 for r in req if r.gap == 0)
    return {
        "required_total": len(req),
        "required_met": met,
        "percent": round(100 * met / len(req)) if req else 0,
        "high_gaps": sum(1 for r in req if r.severity == "high"),
    }
