-- JobPilot AI — initial schema (Phase 1)
-- Applied by Alembic revision 0001_initial_schema. Requires PostgreSQL 13+ (gen_random_uuid is built in).
-- Status/enum-like columns use VARCHAR + CHECK constraints instead of native ENUM types so that
-- adding a new value later is a one-line migration rather than an ALTER TYPE dance.

CREATE OR REPLACE FUNCTION set_updated_at() RETURNS trigger AS $$
BEGIN
    NEW.updated_at = now();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

-- ---------------------------------------------------------------------------
-- Authentication
-- ---------------------------------------------------------------------------
CREATE TABLE users (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    email           VARCHAR(320) NOT NULL,
    password_hash   VARCHAR(255) NOT NULL,
    full_name       VARCHAR(200) NOT NULL,
    is_active       BOOLEAN NOT NULL DEFAULT TRUE,
    last_login_at   TIMESTAMPTZ,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT ck_users_email_lowercase CHECK (email = lower(email))
);
CREATE UNIQUE INDEX uq_users_email ON users (email);

-- Server-side sessions: only a SHA-256 hash of the session token is stored.
CREATE TABLE sessions (
    id               UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id          UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    token_hash       CHAR(64) NOT NULL,
    csrf_token_hash  CHAR(64) NOT NULL,
    user_agent       VARCHAR(500),
    ip_address       INET,
    created_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
    last_seen_at     TIMESTAMPTZ NOT NULL DEFAULT now(),
    expires_at       TIMESTAMPTZ NOT NULL,
    revoked_at       TIMESTAMPTZ
);
CREATE UNIQUE INDEX uq_sessions_token_hash ON sessions (token_hash);
CREATE INDEX ix_sessions_user_id ON sessions (user_id);

-- ---------------------------------------------------------------------------
-- Professional profile
-- ---------------------------------------------------------------------------
CREATE TABLE user_profiles (
    id                      UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id                 UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    full_name               VARCHAR(200) NOT NULL DEFAULT '',
    email                   VARCHAR(320),
    phone                   VARCHAR(40),
    location                VARCHAR(200),
    headline                VARCHAR(300),
    summary                 TEXT,
    preferred_job_titles    TEXT[] NOT NULL DEFAULT '{}',
    preferred_locations     TEXT[] NOT NULL DEFAULT '{}',
    expected_salary_min     NUMERIC(14, 2),
    expected_salary_max     NUMERIC(14, 2),
    salary_currency         CHAR(3) NOT NULL DEFAULT 'INR',
    employment_preferences  JSONB NOT NULL DEFAULT '{}'::jsonb,
    master_resume_path      VARCHAR(500),
    is_sample               BOOLEAN NOT NULL DEFAULT FALSE,
    created_at              TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at              TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT ck_user_profiles_salary_range CHECK (
        expected_salary_min IS NULL OR expected_salary_max IS NULL OR expected_salary_min <= expected_salary_max
    ),
    CONSTRAINT ck_user_profiles_salary_non_negative CHECK (
        (expected_salary_min IS NULL OR expected_salary_min >= 0) AND (expected_salary_max IS NULL OR expected_salary_max >= 0)
    )
);
CREATE UNIQUE INDEX uq_user_profiles_user_id ON user_profiles (user_id);

CREATE TABLE education (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    profile_id      UUID NOT NULL REFERENCES user_profiles(id) ON DELETE CASCADE,
    institution     VARCHAR(300) NOT NULL,
    degree          VARCHAR(200) NOT NULL,
    field_of_study  VARCHAR(200),
    start_date      DATE,
    end_date        DATE,
    grade           VARCHAR(50),
    description     TEXT,
    sort_order      INTEGER NOT NULL DEFAULT 0,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT ck_education_dates CHECK (start_date IS NULL OR end_date IS NULL OR start_date <= end_date)
);
CREATE INDEX ix_education_profile_id ON education (profile_id);

-- Work experience AND internships (distinguished by employment_type).
CREATE TABLE experience (
    id               UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    profile_id       UUID NOT NULL REFERENCES user_profiles(id) ON DELETE CASCADE,
    company          VARCHAR(300) NOT NULL,
    title            VARCHAR(200) NOT NULL,
    employment_type  VARCHAR(20) NOT NULL DEFAULT 'full_time',
    location         VARCHAR(200),
    start_date       DATE NOT NULL,
    end_date         DATE,
    is_current       BOOLEAN NOT NULL DEFAULT FALSE,
    description      TEXT,
    highlights       TEXT[] NOT NULL DEFAULT '{}',
    sort_order       INTEGER NOT NULL DEFAULT 0,
    created_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT ck_experience_employment_type CHECK (
        employment_type IN ('full_time', 'part_time', 'internship', 'contract', 'freelance')
    ),
    CONSTRAINT ck_experience_dates CHECK (end_date IS NULL OR start_date <= end_date),
    CONSTRAINT ck_experience_current_has_no_end CHECK (NOT is_current OR end_date IS NULL)
);
CREATE INDEX ix_experience_profile_id ON experience (profile_id);

CREATE TABLE projects (
    id            UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    profile_id    UUID NOT NULL REFERENCES user_profiles(id) ON DELETE CASCADE,
    name          VARCHAR(200) NOT NULL,
    role          VARCHAR(200),
    description   TEXT,
    url           VARCHAR(500),
    technologies  TEXT[] NOT NULL DEFAULT '{}',
    highlights    TEXT[] NOT NULL DEFAULT '{}',
    start_date    DATE,
    end_date      DATE,
    sort_order    INTEGER NOT NULL DEFAULT 0,
    created_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT ck_projects_dates CHECK (start_date IS NULL OR end_date IS NULL OR start_date <= end_date)
);
CREATE INDEX ix_projects_profile_id ON projects (profile_id);

CREATE TABLE certifications (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    profile_id      UUID NOT NULL REFERENCES user_profiles(id) ON DELETE CASCADE,
    name            VARCHAR(300) NOT NULL,
    issuer          VARCHAR(200),
    issue_date      DATE,
    expiry_date     DATE,
    credential_id   VARCHAR(200),
    credential_url  VARCHAR(500),
    sort_order      INTEGER NOT NULL DEFAULT 0,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT ck_certifications_dates CHECK (issue_date IS NULL OR expiry_date IS NULL OR issue_date <= expiry_date)
);
CREATE INDEX ix_certifications_profile_id ON certifications (profile_id);

CREATE TABLE achievements (
    id           UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    profile_id   UUID NOT NULL REFERENCES user_profiles(id) ON DELETE CASCADE,
    title        VARCHAR(300) NOT NULL,
    description  TEXT,
    achieved_on  DATE,
    sort_order   INTEGER NOT NULL DEFAULT 0,
    created_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at   TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX ix_achievements_profile_id ON achievements (profile_id);

-- ---------------------------------------------------------------------------
-- Skills catalogue + the user's skills with an honest proficiency level
-- ---------------------------------------------------------------------------
CREATE TABLE skills (
    id               UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name             VARCHAR(120) NOT NULL,
    normalized_name  VARCHAR(120) NOT NULL,
    category         VARCHAR(60),
    aliases          TEXT[] NOT NULL DEFAULT '{}',
    created_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT ck_skills_normalized_lowercase CHECK (normalized_name = lower(normalized_name))
);
CREATE UNIQUE INDEX uq_skills_normalized_name ON skills (normalized_name);

-- proficiency: verified = professional/hands-on experience you can evidence,
--              practical_exposure = used in projects/internships but not deep,
--              learning = currently learning. Skills you don't have are simply absent.
CREATE TABLE profile_skills (
    id                UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    profile_id        UUID NOT NULL REFERENCES user_profiles(id) ON DELETE CASCADE,
    skill_id          UUID NOT NULL REFERENCES skills(id) ON DELETE RESTRICT,
    proficiency       VARCHAR(20) NOT NULL,
    years_experience  NUMERIC(4, 1),
    evidence          TEXT,
    created_at        TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at        TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT ck_profile_skills_proficiency CHECK (proficiency IN ('verified', 'practical_exposure', 'learning')),
    CONSTRAINT ck_profile_skills_years CHECK (years_experience IS NULL OR (years_experience >= 0 AND years_experience <= 60))
);
CREATE UNIQUE INDEX uq_profile_skills_profile_skill ON profile_skills (profile_id, skill_id);
CREATE INDEX ix_profile_skills_skill_id ON profile_skills (skill_id);

-- ---------------------------------------------------------------------------
-- Integrations
-- ---------------------------------------------------------------------------
-- OAuth tokens are encrypted by the application (Fernet) before they reach the database.
CREATE TABLE email_accounts (
    id                       UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id                  UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    provider                 VARCHAR(20) NOT NULL DEFAULT 'google',
    email_address            VARCHAR(320) NOT NULL,
    encrypted_refresh_token  BYTEA,
    encrypted_access_token   BYTEA,
    token_expires_at         TIMESTAMPTZ,
    scopes                   TEXT[] NOT NULL DEFAULT '{}',
    status                   VARCHAR(20) NOT NULL DEFAULT 'connected',
    last_synced_at           TIMESTAMPTZ,
    last_error               TEXT,
    created_at               TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at               TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT ck_email_accounts_provider CHECK (provider IN ('google')),
    CONSTRAINT ck_email_accounts_status CHECK (status IN ('connected', 'disconnected', 'error'))
);
CREATE UNIQUE INDEX uq_email_accounts_user_address ON email_accounts (user_id, provider, email_address);

CREATE TABLE job_sources (
    id                UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    key               VARCHAR(40) NOT NULL,
    display_name      VARCHAR(100) NOT NULL,
    integration_type  VARCHAR(20) NOT NULL,
    website_url       VARCHAR(300),
    is_enabled        BOOLEAN NOT NULL DEFAULT TRUE,
    created_at        TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT ck_job_sources_integration_type CHECK (
        integration_type IN ('email_alert', 'official_api', 'public_page', 'manual')
    )
);
CREATE UNIQUE INDEX uq_job_sources_key ON job_sources (key);

-- Reference data (not sample data): the sources JobPilot knows how to read from.
INSERT INTO job_sources (key, display_name, integration_type, website_url) VALUES
    ('gmail',          'Gmail job alerts',      'email_alert', 'https://mail.google.com'),
    ('naukri',         'Naukri',                'email_alert', 'https://www.naukri.com'),
    ('linkedin',       'LinkedIn',              'email_alert', 'https://www.linkedin.com/jobs'),
    ('indeed',         'Indeed',                'email_alert', 'https://www.indeed.com'),
    ('foundit',        'Foundit',               'email_alert', 'https://www.foundit.in'),
    ('company_portal', 'Company career pages',  'public_page', NULL),
    ('manual',         'Manual URL import',     'manual',      NULL);

-- ---------------------------------------------------------------------------
-- Jobs
-- ---------------------------------------------------------------------------
CREATE TABLE jobs (
    id                       UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id                  UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    source_id                UUID NOT NULL REFERENCES job_sources(id) ON DELETE RESTRICT,
    external_id              VARCHAR(200),
    canonical_url            VARCHAR(1000),
    application_url          VARCHAR(2000),
    title                    VARCHAR(300) NOT NULL,
    company_name             VARCHAR(300) NOT NULL,
    company_logo_url         VARCHAR(1000),
    location                 VARCHAR(300),
    is_remote                BOOLEAN NOT NULL DEFAULT FALSE,
    salary_min               NUMERIC(14, 2),
    salary_max               NUMERIC(14, 2),
    salary_currency          CHAR(3),
    salary_text              VARCHAR(200),
    experience_min_years     NUMERIC(4, 1),
    experience_max_years     NUMERIC(4, 1),
    experience_text          VARCHAR(200),
    description_text         TEXT,
    description_fingerprint  CHAR(64),
    description_status       VARCHAR(20) NOT NULL DEFAULT 'pending',
    status                   VARCHAR(30) NOT NULL DEFAULT 'discovered',
    posted_at                TIMESTAMPTZ,
    discovered_at            TIMESTAMPTZ NOT NULL DEFAULT now(),
    raw_metadata             JSONB NOT NULL DEFAULT '{}'::jsonb,
    is_sample                BOOLEAN NOT NULL DEFAULT FALSE,
    created_at               TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at               TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT ck_jobs_description_status CHECK (description_status IN ('pending', 'available', 'missing', 'fetch_failed')),
    CONSTRAINT ck_jobs_status CHECK (status IN (
        'discovered', 'analyzing', 'recommended', 'resume_ready', 'awaiting_approval',
        'applied', 'interview', 'rejected', 'on_hold', 'offer_received'
    )),
    CONSTRAINT ck_jobs_salary_range CHECK (salary_min IS NULL OR salary_max IS NULL OR salary_min <= salary_max),
    CONSTRAINT ck_jobs_experience_range CHECK (
        experience_min_years IS NULL OR experience_max_years IS NULL OR experience_min_years <= experience_max_years
    )
);
-- Duplicate prevention (layer 1 + 2): the same external id from a source, or the same canonical URL.
CREATE UNIQUE INDEX uq_jobs_user_source_external_id ON jobs (user_id, source_id, external_id) WHERE external_id IS NOT NULL;
CREATE UNIQUE INDEX uq_jobs_user_canonical_url ON jobs (user_id, canonical_url) WHERE canonical_url IS NOT NULL;
-- Layer 3 (normalized description fingerprint) is checked by the application, since two
-- legitimately different postings can share boilerplate text.
CREATE INDEX ix_jobs_user_fingerprint ON jobs (user_id, description_fingerprint) WHERE description_fingerprint IS NOT NULL;
CREATE INDEX ix_jobs_user_discovered_at ON jobs (user_id, discovered_at DESC);
CREATE INDEX ix_jobs_user_status ON jobs (user_id, status);

CREATE TABLE job_skills (
    id                UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    job_id            UUID NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,
    skill_id          UUID REFERENCES skills(id) ON DELETE SET NULL,
    raw_name          VARCHAR(120) NOT NULL,
    requirement_type  VARCHAR(20) NOT NULL,
    created_at        TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT ck_job_skills_requirement_type CHECK (requirement_type IN ('mandatory', 'preferred'))
);
CREATE UNIQUE INDEX uq_job_skills_job_name_type ON job_skills (job_id, lower(raw_name), requirement_type);
CREATE INDEX ix_job_skills_skill_id ON job_skills (skill_id);

CREATE TABLE job_matches (
    id                       UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    job_id                   UUID NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,
    profile_id               UUID NOT NULL REFERENCES user_profiles(id) ON DELETE CASCADE,
    overall_score            NUMERIC(5, 2) NOT NULL,
    skill_score              NUMERIC(5, 2) NOT NULL,
    experience_score         NUMERIC(5, 2) NOT NULL,
    location_score           NUMERIC(5, 2) NOT NULL,
    eligibility_score        NUMERIC(5, 2) NOT NULL,
    weights                  JSONB NOT NULL,
    recommendation           VARCHAR(20) NOT NULL,
    hard_eligibility_passed  BOOLEAN NOT NULL DEFAULT TRUE,
    matched_skills           JSONB NOT NULL DEFAULT '[]'::jsonb,
    missing_skills           JSONB NOT NULL DEFAULT '[]'::jsonb,
    explanation              TEXT,
    model_name               VARCHAR(100),
    computed_at              TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT ck_job_matches_scores CHECK (
        overall_score BETWEEN 0 AND 100 AND skill_score BETWEEN 0 AND 100 AND experience_score BETWEEN 0 AND 100
        AND location_score BETWEEN 0 AND 100 AND eligibility_score BETWEEN 0 AND 100
    ),
    CONSTRAINT ck_job_matches_recommendation CHECK (
        recommendation IN ('strong_match', 'worth_reviewing', 'possible', 'low_priority')
    )
);
CREATE UNIQUE INDEX uq_job_matches_job_profile ON job_matches (job_id, profile_id);
CREATE INDEX ix_job_matches_overall_score ON job_matches (overall_score DESC);

-- ---------------------------------------------------------------------------
-- Documents and applications
-- ---------------------------------------------------------------------------
CREATE TABLE resumes (
    id                UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id           UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    job_id            UUID REFERENCES jobs(id) ON DELETE SET NULL,
    parent_resume_id  UUID REFERENCES resumes(id) ON DELETE SET NULL,
    kind              VARCHAR(20) NOT NULL DEFAULT 'resume',
    version           INTEGER NOT NULL DEFAULT 1,
    title             VARCHAR(300) NOT NULL,
    content           JSONB NOT NULL DEFAULT '{}'::jsonb,
    docx_path         VARCHAR(500),
    pdf_path          VARCHAR(500),
    is_master         BOOLEAN NOT NULL DEFAULT FALSE,
    is_sample         BOOLEAN NOT NULL DEFAULT FALSE,
    created_at        TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at        TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT ck_resumes_kind CHECK (kind IN ('resume', 'cover_letter')),
    CONSTRAINT ck_resumes_version_positive CHECK (version >= 1)
);
CREATE UNIQUE INDEX uq_resumes_job_kind_version ON resumes (job_id, kind, version) WHERE job_id IS NOT NULL;
CREATE INDEX ix_resumes_user_created_at ON resumes (user_id, created_at DESC);

CREATE TABLE applications (
    id                 UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id            UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    job_id             UUID NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,
    resume_id          UUID REFERENCES resumes(id) ON DELETE SET NULL,
    cover_letter_id    UUID REFERENCES resumes(id) ON DELETE SET NULL,
    status             VARCHAR(30) NOT NULL DEFAULT 'awaiting_approval',
    approved_at        TIMESTAMPTZ,
    applied_at         TIMESTAMPTZ,
    next_follow_up_at  TIMESTAMPTZ,
    notes              TEXT,
    is_sample          BOOLEAN NOT NULL DEFAULT FALSE,
    created_at         TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at         TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT ck_applications_status CHECK (status IN (
        'discovered', 'analyzing', 'recommended', 'resume_ready', 'awaiting_approval',
        'applied', 'interview', 'rejected', 'on_hold', 'offer_received'
    )),
    -- "Applied" is only ever set by the user clicking "Mark as Applied" after submitting manually.
    CONSTRAINT ck_applications_applied_has_timestamp CHECK (
        status NOT IN ('applied', 'interview', 'offer_received') OR applied_at IS NOT NULL
    )
);
CREATE UNIQUE INDEX uq_applications_job_id ON applications (job_id);
CREATE INDEX ix_applications_user_status ON applications (user_id, status);

CREATE TABLE application_events (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    application_id  UUID NOT NULL REFERENCES applications(id) ON DELETE CASCADE,
    event_type      VARCHAR(40) NOT NULL,
    from_status     VARCHAR(30),
    to_status       VARCHAR(30),
    note            TEXT,
    scheduled_for   TIMESTAMPTZ,
    metadata        JSONB NOT NULL DEFAULT '{}'::jsonb,
    occurred_at     TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT ck_application_events_type CHECK (event_type IN (
        'status_change', 'note', 'interview_scheduled', 'follow_up_set', 'document_attached'
    ))
);
CREATE INDEX ix_application_events_application_id ON application_events (application_id, occurred_at DESC);
CREATE INDEX ix_application_events_scheduled_for ON application_events (scheduled_for) WHERE scheduled_for IS NOT NULL;

-- ---------------------------------------------------------------------------
-- Sync history + audit
-- ---------------------------------------------------------------------------
CREATE TABLE email_sync_history (
    id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    email_account_id    UUID NOT NULL REFERENCES email_accounts(id) ON DELETE CASCADE,
    status              VARCHAR(20) NOT NULL DEFAULT 'running',
    query               VARCHAR(1000),
    messages_scanned    INTEGER NOT NULL DEFAULT 0,
    jobs_found          INTEGER NOT NULL DEFAULT 0,
    jobs_created        INTEGER NOT NULL DEFAULT 0,
    duplicates_skipped  INTEGER NOT NULL DEFAULT 0,
    error_message       TEXT,
    started_at          TIMESTAMPTZ NOT NULL DEFAULT now(),
    finished_at         TIMESTAMPTZ,
    CONSTRAINT ck_email_sync_history_status CHECK (status IN ('running', 'success', 'partial', 'failed')),
    CONSTRAINT ck_email_sync_history_counts CHECK (
        messages_scanned >= 0 AND jobs_found >= 0 AND jobs_created >= 0 AND duplicates_skipped >= 0
    )
);
CREATE INDEX ix_email_sync_history_account_started ON email_sync_history (email_account_id, started_at DESC);

CREATE TABLE audit_logs (
    id           UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id      UUID REFERENCES users(id) ON DELETE SET NULL,
    action       VARCHAR(80) NOT NULL,
    entity_type  VARCHAR(60),
    entity_id    UUID,
    ip_address   INET,
    user_agent   VARCHAR(500),
    details      JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at   TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX ix_audit_logs_user_created_at ON audit_logs (user_id, created_at DESC);

-- ---------------------------------------------------------------------------
-- updated_at triggers
-- ---------------------------------------------------------------------------
DO $$
DECLARE t TEXT;
BEGIN
    FOREACH t IN ARRAY ARRAY[
        'users', 'user_profiles', 'education', 'experience', 'projects', 'certifications',
        'achievements', 'profile_skills', 'email_accounts', 'jobs', 'resumes', 'applications'
    ] LOOP
        EXECUTE format('CREATE TRIGGER trg_%I_updated_at BEFORE UPDATE ON %I FOR EACH ROW EXECUTE FUNCTION set_updated_at()', t, t);
    END LOOP;
END;
$$;
