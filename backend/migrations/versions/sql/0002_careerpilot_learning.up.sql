-- CareerPilot Step 3–4: career goals, learning roadmaps, learning resources, study time.
-- Additive only: no existing table, column or row is modified, apart from one new column on
-- user_profiles with a default. Every new skill reference points at the shared `skills` catalogue.

-- ---------------------------------------------------------------------------
-- Profile extension
-- ---------------------------------------------------------------------------
ALTER TABLE user_profiles ADD COLUMN preferred_industries TEXT[] NOT NULL DEFAULT '{}';

-- ---------------------------------------------------------------------------
-- Career goals
-- ---------------------------------------------------------------------------
CREATE TABLE career_goals (
    id                              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id                         UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    title                           VARCHAR(200) NOT NULL,
    description                     TEXT,
    priority                        SMALLINT NOT NULL DEFAULT 3,
    status                          VARCHAR(20) NOT NULL DEFAULT 'active',
    is_primary                      BOOLEAN NOT NULL DEFAULT FALSE,
    target_date                     DATE,
    preferred_locations             TEXT[] NOT NULL DEFAULT '{}',
    min_experience_years            NUMERIC(4, 1),
    experience_notes                TEXT,
    certification_recommendations   TEXT[] NOT NULL DEFAULT '{}',
    template_key                    VARCHAR(60),
    sort_order                      INTEGER NOT NULL DEFAULT 0,
    created_at                      TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at                      TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT ck_career_goals_priority CHECK (priority BETWEEN 1 AND 5),
    CONSTRAINT ck_career_goals_status CHECK (status IN ('exploring', 'active', 'paused', 'achieved', 'archived')),
    CONSTRAINT ck_career_goals_experience CHECK (min_experience_years IS NULL OR min_experience_years BETWEEN 0 AND 50)
);
CREATE UNIQUE INDEX uq_career_goals_user_title ON career_goals (user_id, lower(title));
-- At most one primary goal per user.
CREATE UNIQUE INDEX uq_career_goals_one_primary ON career_goals (user_id) WHERE is_primary;
CREATE INDEX ix_career_goals_user_id ON career_goals (user_id, sort_order);

-- Required level uses the same scale as profile_skills.proficiency, so gaps never need invented levels.
CREATE TABLE career_goal_skills (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    goal_id         UUID NOT NULL REFERENCES career_goals(id) ON DELETE CASCADE,
    skill_id        UUID NOT NULL REFERENCES skills(id) ON DELETE RESTRICT,
    importance      VARCHAR(10) NOT NULL DEFAULT 'required',
    required_level  VARCHAR(20) NOT NULL DEFAULT 'practical_exposure',
    notes           TEXT,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT ck_career_goal_skills_importance CHECK (importance IN ('required', 'optional')),
    CONSTRAINT ck_career_goal_skills_level CHECK (required_level IN ('learning', 'practical_exposure', 'verified'))
);
CREATE UNIQUE INDEX uq_career_goal_skills_goal_skill ON career_goal_skills (goal_id, skill_id);
CREATE INDEX ix_career_goal_skills_skill_id ON career_goal_skills (skill_id);

-- ---------------------------------------------------------------------------
-- Learning roadmaps: path -> phase -> module -> task
-- ---------------------------------------------------------------------------
CREATE TABLE learning_paths (
    id               UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id          UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    goal_id          UUID REFERENCES career_goals(id) ON DELETE SET NULL,
    title            VARCHAR(200) NOT NULL,
    description      TEXT,
    -- draft = proposed (template or AI) and not yet approved by the user.
    status           VARCHAR(20) NOT NULL DEFAULT 'draft',
    source           VARCHAR(20) NOT NULL DEFAULT 'custom',
    template_key     VARCHAR(60),
    hours_per_week   NUMERIC(4, 1) NOT NULL DEFAULT 7,
    -- ISO weekdays: 1 = Monday ... 7 = Sunday.
    study_days       SMALLINT[] NOT NULL DEFAULT '{1,2,3,4,5}',
    start_date       DATE,
    target_end_date  DATE,
    activated_at     TIMESTAMPTZ,
    paused_at        TIMESTAMPTZ,
    completed_at     TIMESTAMPTZ,
    is_sample        BOOLEAN NOT NULL DEFAULT FALSE,
    created_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT ck_learning_paths_status CHECK (status IN ('draft', 'active', 'paused', 'completed', 'archived')),
    CONSTRAINT ck_learning_paths_source CHECK (source IN ('template', 'custom', 'ai')),
    CONSTRAINT ck_learning_paths_hours CHECK (hours_per_week > 0 AND hours_per_week <= 80),
    CONSTRAINT ck_learning_paths_study_days CHECK (
        cardinality(study_days) BETWEEN 1 AND 7 AND study_days <@ ARRAY[1, 2, 3, 4, 5, 6, 7]::SMALLINT[]
    ),
    CONSTRAINT ck_learning_paths_active_was_approved CHECK (status = 'draft' OR activated_at IS NOT NULL),
    CONSTRAINT ck_learning_paths_dates CHECK (start_date IS NULL OR target_end_date IS NULL OR start_date <= target_end_date)
);
CREATE INDEX ix_learning_paths_user_status ON learning_paths (user_id, status);
CREATE INDEX ix_learning_paths_goal_id ON learning_paths (goal_id);

CREATE TABLE learning_phases (
    id           UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    path_id      UUID NOT NULL REFERENCES learning_paths(id) ON DELETE CASCADE,
    title        VARCHAR(200) NOT NULL,
    description  TEXT,
    sort_order   INTEGER NOT NULL DEFAULT 0,
    created_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at   TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX ix_learning_phases_path_id ON learning_phases (path_id, sort_order);

CREATE TABLE learning_modules (
    id           UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    phase_id     UUID NOT NULL REFERENCES learning_phases(id) ON DELETE CASCADE,
    title        VARCHAR(200) NOT NULL,
    description  TEXT,
    topic        VARCHAR(120),
    skill_id     UUID REFERENCES skills(id) ON DELETE SET NULL,
    sort_order   INTEGER NOT NULL DEFAULT 0,
    created_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at   TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX ix_learning_modules_phase_id ON learning_modules (phase_id, sort_order);
CREATE INDEX ix_learning_modules_skill_id ON learning_modules (skill_id);

CREATE TABLE learning_tasks (
    id                 UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    module_id          UUID NOT NULL REFERENCES learning_modules(id) ON DELETE CASCADE,
    title              VARCHAR(300) NOT NULL,
    description        TEXT,
    topic              VARCHAR(120),
    task_type          VARCHAR(20) NOT NULL DEFAULT 'learn',
    skill_id           UUID REFERENCES skills(id) ON DELETE SET NULL,
    estimated_minutes  INTEGER NOT NULL DEFAULT 60,
    status             VARCHAR(20) NOT NULL DEFAULT 'todo',
    deferred_until     DATE,
    is_milestone       BOOLEAN NOT NULL DEFAULT FALSE,
    is_custom          BOOLEAN NOT NULL DEFAULT FALSE,
    notes              TEXT,
    sort_order         INTEGER NOT NULL DEFAULT 0,
    started_at         TIMESTAMPTZ,
    completed_at       TIMESTAMPTZ,
    created_at         TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at         TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT ck_learning_tasks_type CHECK (task_type IN (
        'learn', 'read', 'watch', 'practice', 'exercise', 'project', 'assessment', 'milestone'
    )),
    CONSTRAINT ck_learning_tasks_status CHECK (status IN ('todo', 'in_progress', 'completed', 'skipped', 'deferred')),
    CONSTRAINT ck_learning_tasks_estimate CHECK (estimated_minutes BETWEEN 1 AND 6000),
    CONSTRAINT ck_learning_tasks_completed_at CHECK ((status = 'completed') = (completed_at IS NOT NULL))
);
CREATE INDEX ix_learning_tasks_module_id ON learning_tasks (module_id, sort_order);
CREATE INDEX ix_learning_tasks_skill_id ON learning_tasks (skill_id);
CREATE INDEX ix_learning_tasks_completed_at ON learning_tasks (completed_at) WHERE completed_at IS NOT NULL;

CREATE TABLE learning_task_prerequisites (
    task_id          UUID NOT NULL REFERENCES learning_tasks(id) ON DELETE CASCADE,
    prerequisite_id  UUID NOT NULL REFERENCES learning_tasks(id) ON DELETE CASCADE,
    created_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (task_id, prerequisite_id),
    CONSTRAINT ck_learning_task_prerequisites_not_self CHECK (task_id <> prerequisite_id)
);
CREATE INDEX ix_learning_task_prerequisites_prereq ON learning_task_prerequisites (prerequisite_id);

-- ---------------------------------------------------------------------------
-- Learning resources (Learning Hub)
-- ---------------------------------------------------------------------------
CREATE TABLE learning_resources (
    id                 UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id            UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    title              VARCHAR(300) NOT NULL,
    description        TEXT,
    url                VARCHAR(2000) NOT NULL,
    provider           VARCHAR(120),
    resource_type      VARCHAR(30) NOT NULL DEFAULT 'documentation',
    difficulty         VARCHAR(20),
    -- "free" is only shown as verified when cost_verified_at is set.
    cost               VARCHAR(20) NOT NULL DEFAULT 'unknown',
    cost_verified_at   TIMESTAMPTZ,
    cost_notes         VARCHAR(300),
    estimated_minutes  INTEGER,
    topic              VARCHAR(120),
    skill_id           UUID REFERENCES skills(id) ON DELETE SET NULL,
    status             VARCHAR(20) NOT NULL DEFAULT 'not_started',
    bookmarked         BOOLEAN NOT NULL DEFAULT FALSE,
    rating             SMALLINT,
    notes              TEXT,
    catalog_key        VARCHAR(80),
    link_status        VARCHAR(20) NOT NULL DEFAULT 'unchecked',
    link_http_status   SMALLINT,
    link_checked_at    TIMESTAMPTZ,
    completed_at       TIMESTAMPTZ,
    is_sample          BOOLEAN NOT NULL DEFAULT FALSE,
    created_at         TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at         TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT ck_learning_resources_type CHECK (resource_type IN (
        'documentation', 'course', 'video', 'article', 'repository', 'lab', 'exercise', 'certification_prep', 'book', 'other'
    )),
    CONSTRAINT ck_learning_resources_difficulty CHECK (difficulty IS NULL OR difficulty IN ('beginner', 'intermediate', 'advanced')),
    CONSTRAINT ck_learning_resources_cost CHECK (cost IN ('free', 'free_tier', 'paid', 'unknown')),
    CONSTRAINT ck_learning_resources_status CHECK (status IN ('not_started', 'in_progress', 'completed')),
    CONSTRAINT ck_learning_resources_rating CHECK (rating IS NULL OR rating BETWEEN 1 AND 5),
    CONSTRAINT ck_learning_resources_minutes CHECK (estimated_minutes IS NULL OR estimated_minutes BETWEEN 1 AND 60000),
    CONSTRAINT ck_learning_resources_link_status CHECK (link_status IN ('unchecked', 'ok', 'redirected', 'broken', 'blocked')),
    CONSTRAINT ck_learning_resources_url_scheme CHECK (url ~* '^https?://')
);
CREATE UNIQUE INDEX uq_learning_resources_user_url ON learning_resources (user_id, url);
CREATE UNIQUE INDEX uq_learning_resources_user_catalog ON learning_resources (user_id, catalog_key) WHERE catalog_key IS NOT NULL;
CREATE INDEX ix_learning_resources_user_skill ON learning_resources (user_id, skill_id);

CREATE TABLE learning_task_resources (
    task_id      UUID NOT NULL REFERENCES learning_tasks(id) ON DELETE CASCADE,
    resource_id  UUID NOT NULL REFERENCES learning_resources(id) ON DELETE CASCADE,
    created_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (task_id, resource_id)
);
CREATE INDEX ix_learning_task_resources_resource ON learning_task_resources (resource_id);

-- ---------------------------------------------------------------------------
-- Study time: recorded activity (never estimates)
-- ---------------------------------------------------------------------------
CREATE TABLE study_sessions (
    id                UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id           UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    task_id           UUID REFERENCES learning_tasks(id) ON DELETE SET NULL,
    path_id           UUID REFERENCES learning_paths(id) ON DELETE SET NULL,
    resource_id       UUID REFERENCES learning_resources(id) ON DELETE SET NULL,
    skill_id          UUID REFERENCES skills(id) ON DELETE SET NULL,
    started_at        TIMESTAMPTZ NOT NULL DEFAULT now(),
    duration_minutes  INTEGER NOT NULL,
    notes             TEXT,
    source            VARCHAR(20) NOT NULL DEFAULT 'manual',
    is_sample         BOOLEAN NOT NULL DEFAULT FALSE,
    created_at        TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT ck_study_sessions_duration CHECK (duration_minutes BETWEEN 1 AND 1440),
    CONSTRAINT ck_study_sessions_source CHECK (source IN ('manual', 'timer'))
);
CREATE INDEX ix_study_sessions_user_started ON study_sessions (user_id, started_at DESC);
CREATE INDEX ix_study_sessions_task_id ON study_sessions (task_id);

-- ---------------------------------------------------------------------------
-- updated_at triggers (set_updated_at() was created in 0001)
-- ---------------------------------------------------------------------------
DO $$
DECLARE t TEXT;
BEGIN
    FOREACH t IN ARRAY ARRAY[
        'career_goals', 'career_goal_skills', 'learning_paths', 'learning_phases',
        'learning_modules', 'learning_tasks', 'learning_resources'
    ] LOOP
        EXECUTE format('CREATE TRIGGER trg_%I_updated_at BEFORE UPDATE ON %I FOR EACH ROW EXECUTE FUNCTION set_updated_at()', t, t);
    END LOOP;
END;
$$;
