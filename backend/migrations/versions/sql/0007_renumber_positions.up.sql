-- CareerPilot: repair repeated positions in custom roadmaps.
-- Data only. Before the _next_order fix, a new phase/module/task could be saved at the same sort_order as an
-- existing one, so display order fell back to the row id. This renumbers every list 0, 1, 2, ... in exactly the
-- order it is shown today (sort_order, then id), so nothing visibly moves. Lists that are already 0..n-1 are
-- untouched.

WITH ranked AS (
    SELECT id, ROW_NUMBER() OVER (PARTITION BY path_id ORDER BY sort_order, id::text) - 1 AS pos FROM learning_phases
)
UPDATE learning_phases t SET sort_order = r.pos FROM ranked r WHERE t.id = r.id AND t.sort_order <> r.pos;

WITH ranked AS (
    SELECT id, ROW_NUMBER() OVER (PARTITION BY phase_id ORDER BY sort_order, id::text) - 1 AS pos FROM learning_modules
)
UPDATE learning_modules t SET sort_order = r.pos FROM ranked r WHERE t.id = r.id AND t.sort_order <> r.pos;

WITH ranked AS (
    SELECT id, ROW_NUMBER() OVER (PARTITION BY module_id ORDER BY sort_order, id::text) - 1 AS pos FROM learning_tasks
)
UPDATE learning_tasks t SET sort_order = r.pos FROM ranked r WHERE t.id = r.id AND t.sort_order <> r.pos;
