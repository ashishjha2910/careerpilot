"""Roadmap planning engine: pure functions, no framework or database imports.

Everything here produces *estimates* from the user's own inputs (task estimates, hours per week,
study days, dependencies). The UI labels these as estimates. Recorded study time comes from
study_sessions, never from here.
"""

from __future__ import annotations

import heapq
from collections import defaultdict
from collections.abc import Hashable, Iterable, Mapping
from dataclasses import dataclass, field
from datetime import date, timedelta

DONE_STATUSES = frozenset({"completed", "skipped"})
MAX_PLAN_DAYS = 3 * 366  # stop planning beyond ~3 years; the result is flagged as truncated
MIN_REMAINING_MINUTES = 15


@dataclass(frozen=True)
class PlanTask:
    id: Hashable
    estimated_minutes: int
    status: str = "todo"
    order: int = 0  # global position in the roadmap (phase, module, task order)
    prerequisites: frozenset = frozenset()
    deferred_until: date | None = None
    spent_minutes: int = 0  # recorded study time so far
    is_milestone: bool = False


@dataclass
class ScheduledTask:
    id: Hashable
    start: date
    end: date
    minutes: int


@dataclass
class Plan:
    scheduled: dict[Hashable, ScheduledTask] = field(default_factory=dict)
    days: dict[date, list[tuple[Hashable, int]]] = field(default_factory=dict)
    completion_date: date | None = None
    daily_capacity_minutes: int = 0
    remaining_minutes: int = 0
    truncated: bool = False
    unschedulable: list[Hashable] = field(default_factory=list)  # e.g. dependency cycles


def remaining_minutes(task: PlanTask) -> int:
    if task.status in DONE_STATUSES:
        return 0
    left = task.estimated_minutes - max(task.spent_minutes, 0)
    # Started but over the estimate: still plan a short slot rather than pretending it's done.
    return max(left, min(MIN_REMAINING_MINUTES, task.estimated_minutes))


def daily_capacity(hours_per_week: float, study_days: Iterable[int]) -> int:
    days = {d for d in study_days if 1 <= d <= 7}
    if not days or hours_per_week <= 0:
        raise ValueError("Need at least one study day and a positive weekly time budget.")
    return max(1, round(hours_per_week * 60 / len(days)))


def build_plan(
    tasks: Iterable[PlanTask],
    *,
    hours_per_week: float,
    study_days: Iterable[int],
    start: date,
    start_day_used_minutes: int = 0,
) -> Plan:
    """Greedy list-scheduling: each study day is filled with the earliest (by roadmap order) task
    whose prerequisites are finished and whose deferral date has passed. Tasks may span days.
    Deferred tasks without a date go after everything else.

    `start_day_used_minutes` is study time already logged on the start day (today); it comes off that
    day's budget, so logging an hour today doesn't leave a full day's plan still showing for today."""
    study = {d for d in study_days if 1 <= d <= 7}
    capacity = daily_capacity(hours_per_week, study)
    all_tasks = {t.id: t for t in tasks}
    open_tasks = {tid: t for tid, t in all_tasks.items() if t.status not in DONE_STATUSES}
    plan = Plan(daily_capacity_minutes=capacity)
    left = {tid: remaining_minutes(t) for tid, t in open_tasks.items()}
    plan.remaining_minutes = sum(left.values())
    if not open_tasks:
        return plan

    def priority(t: PlanTask) -> tuple[int, int]:
        undated_defer = t.status == "deferred" and t.deferred_until is None
        return (1 if undated_defer else 0, t.order)

    # Unfinished prerequisites that are part of this plan (finished ones are already satisfied).
    pending: dict[Hashable, set] = {
        tid: {p for p in t.prerequisites if p in open_tasks} for tid, t in open_tasks.items()
    }
    dependents: dict[Hashable, list] = defaultdict(list)
    for tid, reqs in pending.items():
        for p in reqs:
            dependents[p].append(tid)

    ready: list[tuple[tuple[int, int], str, Hashable]] = []
    for tid, reqs in pending.items():
        if not reqs:
            heapq.heappush(ready, (priority(open_tasks[tid]), str(tid), tid))

    day = start
    finished_today: list[Hashable] = []
    current: Hashable | None = None
    for _ in range(MAX_PLAN_DAYS):
        if day.isoweekday() in study:
            budget = capacity if day != start else max(0, capacity - max(start_day_used_minutes, 0))
            waiting: list = []
            while budget > 0:
                if current is None:
                    # Pick the best ready task that is not deferred past today.
                    while ready:
                        item = heapq.heappop(ready)
                        t = open_tasks[item[2]]
                        if t.deferred_until and t.deferred_until > day:
                            waiting.append(item)
                            continue
                        current = item[2]
                        break
                    if current is None:
                        break
                used = min(budget, left[current])
                left[current] -= used
                budget -= used
                plan.days.setdefault(day, []).append((current, used))
                st = plan.scheduled.get(current)
                if st is None:
                    plan.scheduled[current] = ScheduledTask(current, day, day, used)
                else:
                    st.end, st.minutes = day, st.minutes + used
                if left[current] == 0:
                    finished_today.append(current)
                    # Dependents may start the same day once this finishes.
                    for dep in dependents.get(current, []):
                        pending[dep].discard(current)
                        if not pending[dep]:
                            heapq.heappush(ready, (priority(open_tasks[dep]), str(dep), dep))
                    current = None
            for item in waiting:
                heapq.heappush(ready, item)
        if all(v == 0 for v in left.values()):
            plan.completion_date = day
            break
        if current is None and not ready and all(pending[t] for t, v in left.items() if v > 0):
            break  # only dependency-blocked tasks remain (a cycle)
        day += timedelta(days=1)
    else:
        plan.truncated = True

    plan.unschedulable = [tid for tid, v in left.items() if v > 0 and tid not in plan.scheduled]
    if plan.unschedulable or plan.truncated:
        plan.completion_date = None
    return plan


def week_start(d: date) -> date:
    return d - timedelta(days=d.isoweekday() - 1)


def group_by_week(plan: Plan) -> dict[date, int]:
    weeks: dict[date, int] = defaultdict(int)
    for d, items in plan.days.items():
        weeks[week_start(d)] += sum(m for _, m in items)
    return dict(sorted(weeks.items()))


def progress(tasks: Iterable[PlanTask]) -> dict[str, int]:
    """Progress by estimated effort (skipped tasks are excluded from the total) and by count."""
    total = done = count = completed = skipped = 0
    for t in tasks:
        count += 1
        if t.status == "skipped":
            skipped += 1
            continue
        total += t.estimated_minutes
        if t.status == "completed":
            completed += 1
            done += t.estimated_minutes
    return {
        "percent": round(100 * done / total) if total else 0,
        "completed_minutes": done,
        "total_minutes": total,
        "tasks_total": count,
        "tasks_completed": completed,
        "tasks_skipped": skipped,
    }


def would_create_cycle(prerequisites: Mapping[Hashable, Iterable[Hashable]], task: Hashable, new_prereq: Hashable) -> bool:
    """True if making `task` depend on `new_prereq` would create a dependency cycle."""
    if task == new_prereq:
        return True
    stack, seen = [new_prereq], set()
    while stack:
        node = stack.pop()
        if node == task:
            return True
        if node in seen:
            continue
        seen.add(node)
        stack.extend(prerequisites.get(node, ()))
    return False


def blocked_by(task: PlanTask, statuses: Mapping[Hashable, str]) -> list[Hashable]:
    """Prerequisites that are not yet completed or skipped."""
    return [p for p in task.prerequisites if statuses.get(p) not in DONE_STATUSES]
