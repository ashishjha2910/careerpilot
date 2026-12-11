import pytest

from app.core.gaps import Requirement, analyze, coverage


def R(skill, level="verified", importance="required", priority=1, goal="Cloud Engineer"):
    return Requirement(skill_id=skill, skill_name=skill.title(), required_level=level, importance=importance,
                       goal_id=goal, goal_title=goal, goal_priority=priority)


def test_current_level_only_from_profile_and_severity():
    rows = {r.skill_id: r for r in analyze(
        [R("linux"), R("aws"), R("python", "practical_exposure")],
        {"linux": "practical_exposure", "python": "verified"},
    )}
    assert rows["aws"].current_level == "none" and rows["aws"].severity == "high"
    assert rows["linux"].severity == "low"
    assert rows["python"].gap == 0 and rows["python"].severity == "met" and rows["python"].priority_score == 0


def test_learning_never_counts_as_met():
    row = analyze([R("docker", "practical_exposure")], {"docker": "learning"})[0]
    assert row.gap == 1 and row.severity == "low"


def test_merging_across_goals_takes_highest_level_and_required():
    rows = analyze([R("linux", "practical_exposure", "optional", 3, "Network Engineer"), R("linux", "verified", "required", 2, "DevOps")], {})
    assert len(rows) == 1
    r = rows[0]
    assert r.required_level == "verified" and r.importance == "required"
    assert set(r.goals) == {"Network Engineer", "DevOps"}


def test_priority_uses_importance_demand_and_dependencies():
    base = analyze([R("a"), R("b", importance="optional")], {})
    assert base[0].skill_id == "a" and base[0].priority_score > base[1].priority_score

    with_demand = {r.skill_id: r for r in analyze([R("a"), R("b")], {}, demand={"b": 10})}
    assert with_demand["b"].priority_score > with_demand["a"].priority_score
    assert any("collected job" in reason for reason in with_demand["b"].reasons)

    dep = {r.skill_id: r for r in analyze([R("a"), R("b")], {}, dependency_rank={"a": 1.0})}
    assert dep["a"].priority_score > dep["b"].priority_score


def test_scores_bounded():
    r = analyze([R("x")], {}, demand={"x": 999}, dependency_rank={"x": 5})[0]
    assert 0 <= r.priority_score <= 100


def test_invalid_level_rejected():
    with pytest.raises(ValueError):
        analyze([R("x", level="expert")], {})


def test_coverage_counts_required_only():
    rows = analyze([R("a"), R("b"), R("c", importance="optional")], {"a": "verified"})
    c = coverage(rows)
    assert c == {"required_total": 2, "required_met": 1, "percent": 50, "high_gaps": 1}
