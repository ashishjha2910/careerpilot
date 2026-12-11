"""Content integrity: templates only reference real catalogue entries, valid types and acyclic dependencies."""

from urllib.parse import urlsplit

import pytest

from app.content.goals import GOAL_TEMPLATES, GOAL_TEMPLATES_BY_KEY
from app.content.resources import CATALOG
from app.content.roadmaps import ROADMAP_TEMPLATES, ROADMAP_TEMPLATES_BY_KEY, template_summary
from app.core.constants import COSTS, DIFFICULTIES, LEVELS, RESOURCE_TYPES, TASK_TYPES
from app.core.planning import would_create_cycle

KEYS = {r["key"] for r in CATALOG}


def test_catalog_entries_are_well_formed():
    urls = [r["url"] for r in CATALOG]
    assert len(urls) == len(set(urls)), "duplicate URL"
    for r in CATALOG:
        parts = urlsplit(r["url"])
        assert parts.scheme == "https" and parts.netloc, r["key"]
        assert r["resource_type"] in RESOURCE_TYPES and r["difficulty"] in DIFFICULTIES and r["cost"] in COSTS
        # Never claim "free" without saying what was checked.
        if r["cost"] == "free":
            assert "checked" in r["cost_notes"], r["key"]


@pytest.mark.parametrize("template", ROADMAP_TEMPLATES, ids=lambda t: t["key"])
def test_roadmap_templates(template):
    module_keys = set()
    deps: dict[str, list[str]] = {}
    for phase in template["phases"]:
        assert phase["modules"], phase["title"]
        for m in phase["modules"]:
            assert m["key"] not in module_keys, f"duplicate module key {m['key']}"
            module_keys.add(m["key"])
            deps[m["key"]] = m["requires"]
            assert m["tasks"]
            for title, ttype, minutes, res in m["tasks"]:
                assert title and ttype in TASK_TYPES and 1 <= minutes <= 6000
                assert set(res) <= KEYS, f"unknown resource in {title}: {set(res) - KEYS}"
    for key, reqs in deps.items():
        assert set(reqs) <= module_keys, f"{key} requires unknown module"
    # No cycles: adding each edge one at a time never closes a loop.
    graph: dict[str, list[str]] = {}
    for key, reqs in deps.items():
        for r in reqs:
            assert not would_create_cycle(graph, key, r), f"cycle via {key} -> {r}"
            graph.setdefault(key, []).append(r)
    s = template_summary(template)
    assert s["task_count"] > 0 and s["estimated_hours"] > 0


def test_goal_templates_reference_valid_levels_and_roadmaps():
    assert len(GOAL_TEMPLATES_BY_KEY) == len(GOAL_TEMPLATES)
    for g in GOAL_TEMPLATES:
        names = [s["skill"].lower() for s in g["required"] + g["optional"]]
        assert len(names) == len(set(names)), f"duplicate skill in {g['key']}"
        assert all(s["level"] in LEVELS for s in g["required"] + g["optional"])
        assert g["roadmap_template"] is None or g["roadmap_template"] in ROADMAP_TEMPLATES_BY_KEY
