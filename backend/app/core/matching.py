"""Explainable match score (pure; architecture doc §6).

    overall = 0.50·skills + 0.20·experience + 0.15·location + 0.15·eligibility   (weights configurable)

- Skills: mandatory requirements weigh 2, preferred 1. Credit per level: verified 1.0, practical_exposure 0.6,
  learning 0.25 (learning never counts as a match on a resume), missing 0.
- Experience: within range = 100; under the minimum loses 20 points per missing year (internships count half);
  overqualified beyond the maximum loses 5 per extra year, floored at 60.
- Location: remote job and open to remote = 100; city matches a preferred location = 100; open to relocate = 70;
  unknown = 60; otherwise 30.
- Eligibility: degree requirement vs education on file, and fewer than half of the mandatory skills covered.
  Hard gaps cap the overall score below the "worth reviewing" band.

The score prioritises which jobs to look at first. It does not predict hiring outcomes.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date

LEVEL_CREDIT = {"verified": 1.0, "practical_exposure": 0.6, "learning": 0.25}
DEFAULT_WEIGHTS = {"skills": 0.50, "experience": 0.20, "location": 0.15, "eligibility": 0.15}


@dataclass
class Requirement:
    name: str
    normalized: str
    requirement: str  # mandatory | preferred


@dataclass
class ProfileFacts:
    skills: dict[str, str]  # normalized skill name (and aliases) -> level
    years: float
    locations: list[str] = field(default_factory=list)
    work_modes: list[str] = field(default_factory=list)
    willing_to_relocate: bool | None = None
    has_degree: bool = False


@dataclass
class JobFacts:
    requirements: list[Requirement]
    experience_min: float | None = None
    experience_max: float | None = None
    work_mode: str | None = None
    is_remote: bool = False
    location: str | None = None
    degree_required: bool = False


@dataclass
class MatchResult:
    overall: float
    skills: float
    experience: float
    location: float
    eligibility: float
    recommendation: str
    hard_eligibility_passed: bool
    matched: list[dict]
    missing: list[dict]
    reasons: list[str]
    weights: dict


def experience_years(entries: list[tuple[date, date | None, str]], today: date) -> float:
    """Total years from (start, end, employment_type) without double-counting overlaps; internships count half."""
    spans: dict[str, list[tuple[date, date]]] = {"full": [], "intern": []}
    for start, end, kind in entries:
        spans["intern" if kind in ("internship", "trainee") else "full"].append((start, min(end or today, today)))

    def merged_days(items: list[tuple[date, date]]) -> int:
        total, cur = 0, None
        for s, e in sorted(i for i in items if i[1] > i[0]):
            if cur is None or s > cur[1]:
                if cur:
                    total += (cur[1] - cur[0]).days
                cur = [s, e]
            else:
                cur[1] = max(cur[1], e)
        if cur:
            total += (cur[1] - cur[0]).days
        return total

    return round(merged_days(spans["full"]) / 365.25 + 0.5 * merged_days(spans["intern"]) / 365.25, 1)


def _band(score: float, thresholds: tuple[int, int, int]) -> str:
    strong, review, possible = thresholds
    if score >= strong:
        return "strong_match"
    if score >= review:
        return "worth_reviewing"
    if score >= possible:
        return "possible"
    return "low_priority"


def compute(profile: ProfileFacts, job: JobFacts, weights: dict | None = None,
            thresholds: tuple[int, int, int] = (85, 70, 50)) -> MatchResult:
    w = {**DEFAULT_WEIGHTS, **(weights or {})}
    reasons: list[str] = []

    # ---- skills
    matched, missing = [], []
    earned = possible = 0.0
    mand_total = mand_covered = 0
    for req in job.requirements:
        weight = 2.0 if req.requirement == "mandatory" else 1.0
        level = profile.skills.get(req.normalized)
        credit = LEVEL_CREDIT.get(level or "", 0.0)
        possible += weight
        earned += weight * credit
        entry = {"name": req.name, "requirement": req.requirement, "level": level}
        (matched if level else missing).append(entry)
        if req.requirement == "mandatory":
            mand_total += 1
            if level in ("verified", "practical_exposure"):
                mand_covered += 1
    if possible:
        skill_score = 100.0 * earned / possible
        reasons.append(f"Skills: {len(matched)} of {len(job.requirements)} listed skills are on your profile "
                       f"({mand_covered}/{mand_total} required ones at practical level or better).")
    else:
        skill_score = 50.0
        reasons.append("Skills: no recognisable skills in the description, so the skill score is neutral (50).")

    # ---- experience
    lo, hi = job.experience_min, job.experience_max
    if lo is None:
        exp_score = 70.0
        reasons.append("Experience: not stated in the description (neutral 70).")
    elif profile.years + 1e-9 >= lo:
        exp_score = 100.0
        if hi is not None and profile.years > hi:
            exp_score = max(60.0, 100.0 - 5.0 * (profile.years - hi))
            reasons.append(f"Experience: {profile.years:g} years vs {lo:g}–{hi:g} asked (above the range).")
        else:
            reasons.append(f"Experience: {profile.years:g} years meets the {lo:g}+ years asked.")
    else:
        gap = lo - profile.years
        exp_score = max(0.0, 100.0 - 20.0 * gap)
        reasons.append(f"Experience: {profile.years:g} years vs {lo:g}+ asked ({gap:g} short).")

    # ---- location
    wants_remote = "remote" in profile.work_modes
    job_remote = job.is_remote or job.work_mode == "remote"
    loc = (job.location or "").lower()
    if job_remote and (wants_remote or not profile.work_modes):
        loc_score, why = 100.0, "remote role"
    elif loc and any(p.strip().lower() and p.strip().lower() in loc for p in profile.locations):
        loc_score, why = 100.0, "in one of your preferred locations"
    elif not loc and not job_remote:
        loc_score, why = 60.0, "location not stated"
    elif profile.willing_to_relocate:
        loc_score, why = 70.0, "outside your preferred locations, and you're open to relocating"
    else:
        loc_score, why = 30.0, "outside your preferred locations"
    reasons.append(f"Location: {why}.")

    # ---- eligibility (hard checks)
    hard_gaps = []
    if job.degree_required and not profile.has_degree:
        hard_gaps.append("a degree is required and none is on your profile")
    if mand_total >= 2 and mand_covered / mand_total < 0.5:
        hard_gaps.append(f"only {mand_covered} of {mand_total} required skills are at practical level or better")
    if lo is not None and lo - profile.years >= 3:
        hard_gaps.append(f"the role asks for {lo:g}+ years")
    elig_score = 100.0 if not hard_gaps else max(0.0, 100.0 - 40.0 * len(hard_gaps))
    reasons.append("Eligibility: no hard gaps found." if not hard_gaps else "Eligibility: " + "; ".join(hard_gaps) + ".")

    overall = w["skills"] * skill_score + w["experience"] * exp_score + w["location"] * loc_score + w["eligibility"] * elig_score
    overall /= sum(w.values()) or 1.0
    passed = not hard_gaps
    if not passed:
        cap = thresholds[1] - 1
        if overall > cap:
            reasons.append(f"Capped at {cap} because of the hard gaps above.")
        overall = min(overall, cap)
    r = lambda x: round(max(0.0, min(100.0, x)), 1)  # noqa: E731
    return MatchResult(
        overall=r(overall), skills=r(skill_score), experience=r(exp_score), location=r(loc_score), eligibility=r(elig_score),
        recommendation=_band(r(overall), thresholds), hard_eligibility_passed=passed, matched=matched, missing=missing,
        reasons=reasons, weights=w,
    )
