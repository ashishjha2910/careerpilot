from datetime import date, timedelta

import pytest

from app.core.planning import (
    PlanTask,
    blocked_by,
    build_plan,
    daily_capacity,
    group_by_week,
    progress,
    remaining_minutes,
    would_create_cycle,
)

MON = date(2026, 11, 30)  # a Monday
WEEKDAYS = [1, 2, 3, 4, 5]


def T(id, minutes=60, order=0, **kw):
    return PlanTask(id=id, estimated_minutes=minutes, order=order, **kw)


def test_daily_capacity():
    assert daily_capacity(10, WEEKDAYS) == 120
    assert daily_capacity(7, [6, 7]) == 210
    with pytest.raises(ValueError):
        daily_capacity(5, [])


def test_tasks_fill_study_days_in_order_and_skip_weekends():
    tasks = [T("a", 120, 0), T("b", 120, 1), T("c", 240, 2)]
    plan = build_plan(tasks, hours_per_week=10, study_days=WEEKDAYS, start=MON)  # 120 min/day
    assert plan.scheduled["a"].start == MON
    assert plan.scheduled["b"].start == MON + timedelta(days=1)
    assert plan.scheduled["c"].start == MON + timedelta(days=2)
    assert plan.scheduled["c"].end == MON + timedelta(days=3)
    assert plan.completion_date == MON + timedelta(days=3)
    assert plan.remaining_minutes == 480


def test_start_on_weekend_moves_to_next_study_day():
    plan = build_plan([T("a", 60)], hours_per_week=5, study_days=WEEKDAYS, start=MON - timedelta(days=2))
    assert plan.scheduled["a"].start == MON


def test_task_spanning_days_and_sharing_a_day():
    plan = build_plan([T("a", 90, 0), T("b", 90, 1)], hours_per_week=5, study_days=WEEKDAYS, start=MON)  # 60/day
    assert plan.days[MON] == [("a", 60)]
    assert plan.days[MON + timedelta(days=1)] == [("a", 30), ("b", 30)]
    assert plan.completion_date == MON + timedelta(days=2)


def test_prerequisites_override_list_order():
    tasks = [T("advanced", 60, 0, prerequisites=frozenset({"basics"})), T("basics", 60, 1)]
    plan = build_plan(tasks, hours_per_week=5, study_days=WEEKDAYS, start=MON)
    assert plan.scheduled["basics"].start < plan.scheduled["advanced"].start


def test_completed_prerequisites_are_satisfied_and_completed_tasks_not_planned():
    tasks = [T("done", 60, 0, status="completed"), T("next", 60, 1, prerequisites=frozenset({"done"}))]
    plan = build_plan(tasks, hours_per_week=5, study_days=WEEKDAYS, start=MON)
    assert "done" not in plan.scheduled
    assert plan.scheduled["next"].start == MON


def test_deferred_with_date_waits_and_others_go_first():
    tasks = [T("later", 60, 0, status="deferred", deferred_until=MON + timedelta(days=7)), T("now", 60, 1)]
    plan = build_plan(tasks, hours_per_week=5, study_days=WEEKDAYS, start=MON)
    assert plan.scheduled["now"].start == MON
    assert plan.scheduled["later"].start == MON + timedelta(days=7)


def test_deferred_without_date_goes_last():
    tasks = [T("x", 60, 0, status="deferred"), T("y", 60, 1), T("z", 60, 2)]
    plan = build_plan(tasks, hours_per_week=5, study_days=WEEKDAYS, start=MON)
    assert plan.scheduled["x"].start > plan.scheduled["z"].start


def test_recorded_time_reduces_remaining_but_never_to_zero_while_open():
    assert remaining_minutes(T("a", 60, spent_minutes=20, status="in_progress")) == 40
    assert remaining_minutes(T("a", 60, spent_minutes=200, status="in_progress")) == 15
    assert remaining_minutes(T("a", 60, status="skipped")) == 0


def test_cycle_leaves_tasks_unschedulable_and_no_fake_completion_date():
    tasks = [T("a", 60, 0, prerequisites=frozenset({"b"})), T("b", 60, 1, prerequisites=frozenset({"a"})), T("c", 60, 2)]
    plan = build_plan(tasks, hours_per_week=5, study_days=WEEKDAYS, start=MON)
    assert set(plan.unschedulable) == {"a", "b"}
    assert plan.completion_date is None
    assert "c" in plan.scheduled


def test_nothing_left():
    plan = build_plan([T("a", status="completed")], hours_per_week=5, study_days=WEEKDAYS, start=MON)
    assert plan.scheduled == {} and plan.completion_date is None and plan.remaining_minutes == 0


def test_weekly_grouping():
    plan = build_plan([T("a", 600)], hours_per_week=5, study_days=WEEKDAYS, start=MON)  # 60/day, 10 days
    weeks = group_by_week(plan)
    assert list(weeks.values()) == [300, 300]


def test_progress_excludes_skipped():
    p = progress([T("a", 60, status="completed"), T("b", 60), T("c", 600, status="skipped")])
    assert p["percent"] == 50 and p["tasks_skipped"] == 1 and p["total_minutes"] == 120


def test_cycle_detection():
    prereqs = {"b": ["a"], "c": ["b"]}
    assert would_create_cycle(prereqs, "a", "c")  # a would depend on c, but c -> b -> a
    assert not would_create_cycle(prereqs, "c", "a")
    assert would_create_cycle(prereqs, "a", "a")


def test_blocked_by():
    t = T("x", prerequisites=frozenset({"a", "b"}))
    assert blocked_by(t, {"a": "completed", "b": "todo"}) == ["b"]


def test_time_already_logged_today_comes_off_todays_budget():
    tasks = [T("a", 120, 0), T("b", 120, 1)]
    plan = build_plan(tasks, hours_per_week=10, study_days=WEEKDAYS, start=MON, start_day_used_minutes=90)  # 120/day
    assert plan.days[MON] == [("a", 30)]  # 120 - 90 left today
    assert plan.days[MON + timedelta(days=1)] == [("a", 90), ("b", 30)]  # later days get the full budget


def test_logging_more_than_a_day_leaves_nothing_for_today():
    plan = build_plan([T("a", 120)], hours_per_week=10, study_days=WEEKDAYS, start=MON, start_day_used_minutes=500)
    assert MON not in plan.days
    assert plan.scheduled["a"].start == MON + timedelta(days=1)


def test_used_minutes_only_apply_to_the_start_day_when_it_is_a_study_day():
    sat = MON + timedelta(days=5)
    plan = build_plan([T("a", 60)], hours_per_week=10, study_days=WEEKDAYS, start=sat, start_day_used_minutes=120)
    assert plan.scheduled["a"].start == MON + timedelta(days=7)
    assert plan.days[MON + timedelta(days=7)] == [("a", 60)]
