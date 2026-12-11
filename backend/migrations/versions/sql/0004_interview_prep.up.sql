-- CareerPilot Step 6: Interview Preparation.
-- Additive only: four new tables, no change to existing tables or rows.
--
-- interview_questions  shared, curated catalogue (synced from app/content/interview_questions.py by key)
-- interview_sessions   one practice run per row (flashcards, quiz, timed assessment, mock interview), owned by a user
-- interview_attempts   one row per question inside a session: answer, server-computed result, self-rating
-- interview_bookmarks  questions a user marked for later practice

-- ---------------------------------------------------------------------------
-- interview_questions
-- ---------------------------------------------------------------------------
CREATE TABLE interview_questions (
    id                    UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    -- Stable key from the curated catalogue. Questions are matched on it when the catalogue is synced,
    -- so attempt history survives edits. Removed entries are deactivated, never deleted.
    catalog_key           VARCHAR(80) NOT NULL,
    catalog_version       VARCHAR(64) NOT NULL,
    -- Free text so the catalogue can grow without schema changes.
    category              VARCHAR(80) NOT NULL,
    topic                 VARCHAR(120) NOT NULL,
    skill_id              UUID REFERENCES skills (id) ON DELETE SET NULL,
    difficulty            VARCHAR(20) NOT NULL,
    question_type         VARCHAR(20) NOT NULL,
    question              TEXT NOT NULL,
    expected_answer       TEXT NOT NULL,
    explanation           TEXT,
    example               TEXT,
    follow_ups            TEXT[] NOT NULL DEFAULT '{}',
    tags                  TEXT[] NOT NULL DEFAULT '{}',
    -- Multiple-choice options (JSON array of strings) and the index of the correct one.
    -- The correct index is never sent to a client while a quiz or assessment is running.
    choices               JSONB,
    -- Optional quiz stem when the options answer a narrower question than the open-ended text.
    choice_prompt         TEXT,
    correct_choice        SMALLINT,
    reference_url         VARCHAR(500),
    -- Set only when a person actually opened the link and confirmed it. NULL = not checked.
    reference_checked_on  DATE,
    is_active             BOOLEAN NOT NULL DEFAULT TRUE,
    created_at            TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at            TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT uq_interview_questions_catalog_key UNIQUE (catalog_key),
    CONSTRAINT ck_interview_questions_difficulty CHECK (difficulty IN ('beginner', 'intermediate', 'advanced')),
    CONSTRAINT ck_interview_questions_type CHECK (question_type IN ('conceptual', 'practical', 'scenario', 'behavioural', 'multiple_choice')),
    CONSTRAINT ck_interview_questions_text CHECK (length(btrim(question)) BETWEEN 1 AND 2000 AND length(btrim(expected_answer)) >= 1),
    CONSTRAINT ck_interview_questions_choices CHECK (
        (choices IS NULL AND correct_choice IS NULL)
        OR (jsonb_typeof(choices) = 'array'
            AND jsonb_array_length(choices) BETWEEN 2 AND 6
            AND correct_choice IS NOT NULL
            AND correct_choice >= 0
            AND correct_choice < jsonb_array_length(choices))
    ),
    CONSTRAINT ck_interview_questions_mc_has_choices CHECK (question_type <> 'multiple_choice' OR choices IS NOT NULL),
    CONSTRAINT ck_interview_questions_choice_prompt CHECK (choice_prompt IS NULL OR choices IS NOT NULL),
    CONSTRAINT ck_interview_questions_reference_url_scheme CHECK (reference_url IS NULL OR reference_url ~* '^https?://'),
    CONSTRAINT ck_interview_questions_reference_checked CHECK (reference_checked_on IS NULL OR reference_url IS NOT NULL)
);
CREATE INDEX ix_interview_questions_category_topic ON interview_questions (category, topic) WHERE is_active;
CREATE INDEX ix_interview_questions_difficulty ON interview_questions (difficulty) WHERE is_active;
CREATE INDEX ix_interview_questions_skill_id ON interview_questions (skill_id);

-- ---------------------------------------------------------------------------
-- interview_sessions
-- ---------------------------------------------------------------------------
CREATE TABLE interview_sessions (
    id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id             UUID NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    kind                VARCHAR(20) NOT NULL,
    mock_type           VARCHAR(30),
    status              VARCHAR(20) NOT NULL DEFAULT 'in_progress',
    difficulty          VARCHAR(20),                         -- NULL = mixed
    filters             JSONB NOT NULL DEFAULT '{}'::jsonb,  -- the validated setup (categories, topics, pool)
    question_count      SMALLINT NOT NULL,
    time_limit_seconds  INTEGER,
    started_at          TIMESTAMPTZ NOT NULL DEFAULT now(),
    -- Server-side deadline for timed assessments: started_at + time_limit_seconds.
    deadline_at         TIMESTAMPTZ,
    finished_at         TIMESTAMPTZ,
    score_correct       SMALLINT,
    score_total         SMALLINT,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at          TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT ck_interview_sessions_kind CHECK (kind IN ('flashcards', 'quiz', 'assessment', 'mock_interview')),
    CONSTRAINT ck_interview_sessions_mock_type CHECK (mock_type IS NULL OR mock_type IN (
        'technical', 'behavioural', 'system_design', 'networking_infrastructure', 'security_operations', 'cloud_devops'
    )),
    CONSTRAINT ck_interview_sessions_mock_type_kind CHECK ((kind = 'mock_interview') = (mock_type IS NOT NULL)),
    CONSTRAINT ck_interview_sessions_status CHECK (status IN ('in_progress', 'submitted', 'expired', 'abandoned')),
    CONSTRAINT ck_interview_sessions_difficulty CHECK (difficulty IS NULL OR difficulty IN ('beginner', 'intermediate', 'advanced')),
    CONSTRAINT ck_interview_sessions_count CHECK (question_count BETWEEN 1 AND 50),
    CONSTRAINT ck_interview_sessions_time_limit CHECK (time_limit_seconds IS NULL OR time_limit_seconds BETWEEN 60 AND 10800),
    CONSTRAINT ck_interview_sessions_timed_kind CHECK ((kind = 'assessment') = (time_limit_seconds IS NOT NULL)),
    CONSTRAINT ck_interview_sessions_deadline CHECK (
        (time_limit_seconds IS NULL AND deadline_at IS NULL)
        OR (time_limit_seconds IS NOT NULL AND deadline_at = started_at + make_interval(secs => time_limit_seconds))
    ),
    CONSTRAINT ck_interview_sessions_finished CHECK ((status = 'in_progress') = (finished_at IS NULL)),
    CONSTRAINT ck_interview_sessions_expired_timed CHECK (status <> 'expired' OR kind = 'assessment'),
    CONSTRAINT ck_interview_sessions_score CHECK (
        (score_correct IS NULL AND score_total IS NULL)
        OR (score_total >= 0 AND score_correct BETWEEN 0 AND score_total)
    ),
    -- A finished quiz or assessment always carries its server-computed score.
    CONSTRAINT ck_interview_sessions_scored CHECK (
        kind NOT IN ('quiz', 'assessment') OR status NOT IN ('submitted', 'expired') OR score_total IS NOT NULL
    )
);
CREATE INDEX ix_interview_sessions_user_created ON interview_sessions (user_id, created_at DESC);
CREATE INDEX ix_interview_sessions_user_active ON interview_sessions (user_id, kind) WHERE status = 'in_progress';

-- ---------------------------------------------------------------------------
-- interview_attempts
-- ---------------------------------------------------------------------------
CREATE TABLE interview_attempts (
    id               UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    session_id       UUID NOT NULL REFERENCES interview_sessions (id) ON DELETE CASCADE,
    -- RESTRICT: history must never silently lose its question (the catalogue deactivates instead).
    question_id      UUID NOT NULL REFERENCES interview_questions (id) ON DELETE RESTRICT,
    position         SMALLINT NOT NULL,
    -- Per-attempt shuffled option order (choice_order[display position] = original index), so the
    -- position of the correct option never gives it away. selected_choice holds the ORIGINAL index.
    choice_order     SMALLINT[],
    selected_choice  SMALLINT,
    answer_text      TEXT,
    is_correct       BOOLEAN,             -- computed by the server on submit; NULL for flashcards / mock interviews
    self_rating      VARCHAR(20),
    answered_at      TIMESTAMPTZ,
    revealed_at      TIMESTAMPTZ,
    created_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT uq_interview_attempts_session_question UNIQUE (session_id, question_id),
    CONSTRAINT uq_interview_attempts_session_position UNIQUE (session_id, position),
    CONSTRAINT ck_interview_attempts_position CHECK (position >= 0),
    CONSTRAINT ck_interview_attempts_choice CHECK (selected_choice IS NULL OR selected_choice BETWEEN 0 AND 5),
    CONSTRAINT ck_interview_attempts_choice_order CHECK (choice_order IS NULL OR cardinality(choice_order) BETWEEN 2 AND 6),
    CONSTRAINT ck_interview_attempts_answer_len CHECK (answer_text IS NULL OR length(answer_text) <= 10000),
    CONSTRAINT ck_interview_attempts_self_rating CHECK (self_rating IS NULL OR self_rating IN ('known', 'partial', 'needs_practice'))
);
CREATE INDEX ix_interview_attempts_question_id ON interview_attempts (question_id);

-- ---------------------------------------------------------------------------
-- interview_bookmarks
-- ---------------------------------------------------------------------------
CREATE TABLE interview_bookmarks (
    user_id      UUID NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    question_id  UUID NOT NULL REFERENCES interview_questions (id) ON DELETE CASCADE,
    created_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (user_id, question_id)
);
CREATE INDEX ix_interview_bookmarks_question_id ON interview_bookmarks (question_id);

-- ---------------------------------------------------------------------------
-- updated_at triggers (set_updated_at() was created in 0001)
-- ---------------------------------------------------------------------------
CREATE TRIGGER trg_interview_questions_updated_at BEFORE UPDATE ON interview_questions FOR EACH ROW EXECUTE FUNCTION set_updated_at();
CREATE TRIGGER trg_interview_sessions_updated_at BEFORE UPDATE ON interview_sessions FOR EACH ROW EXECUTE FUNCTION set_updated_at();
CREATE TRIGGER trg_interview_attempts_updated_at BEFORE UPDATE ON interview_attempts FOR EACH ROW EXECUTE FUNCTION set_updated_at();
