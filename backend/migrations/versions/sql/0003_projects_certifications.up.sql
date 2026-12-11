-- CareerPilot Step 5: Projects & Certifications.
-- Extends the existing profile tables (they stay the single source of truth for resumes) instead of
-- creating parallel tables. Additive only: new nullable/defaulted columns, two link tables to the
-- shared skills catalogue, and constraints. No existing value is changed except the new `status`
-- column, which is backfilled from end_date (without touching updated_at).

-- ---------------------------------------------------------------------------
-- projects
-- ---------------------------------------------------------------------------
ALTER TABLE projects
    ADD COLUMN problem_statement  TEXT,
    ADD COLUMN solution           TEXT,
    -- 'other' for rows that existed before this step: we don't know their category.
    ADD COLUMN category           VARCHAR(30) NOT NULL DEFAULT 'other',
    ADD COLUMN status             VARCHAR(20) NOT NULL DEFAULT 'planning',
    ADD COLUMN is_featured        BOOLEAN NOT NULL DEFAULT FALSE,
    -- measurable outcomes; key achievements keep living in the existing `highlights` column
    ADD COLUMN outcomes           TEXT[] NOT NULL DEFAULT '{}',
    ADD COLUMN demo_url           VARCHAR(500),
    ADD COLUMN documentation_url  VARCHAR(500);
-- The existing `url` column is the repository URL.

-- Backfill status for pre-existing projects: an end date means it was finished.
-- The updated_at trigger is paused so existing rows keep their real modification time.
ALTER TABLE projects DISABLE TRIGGER trg_projects_updated_at;
UPDATE projects SET status = CASE WHEN end_date IS NOT NULL THEN 'completed' ELSE 'in_progress' END;
ALTER TABLE projects ENABLE TRIGGER trg_projects_updated_at;

ALTER TABLE projects
    ADD CONSTRAINT ck_projects_status CHECK (status IN ('planning', 'in_progress', 'completed', 'archived')),
    ADD CONSTRAINT ck_projects_category CHECK (category IN (
        'personal', 'academic', 'professional', 'open_source', 'freelance', 'hackathon', 'other'
    )),
    ADD CONSTRAINT ck_projects_planning_not_completed CHECK (status <> 'planning' OR end_date IS NULL),
    ADD CONSTRAINT ck_projects_demo_url_scheme CHECK (demo_url IS NULL OR demo_url ~* '^https?://'),
    ADD CONSTRAINT ck_projects_documentation_url_scheme CHECK (documentation_url IS NULL OR documentation_url ~* '^https?://');
-- NOT VALID: enforced for every new/updated row without failing on legacy data the API already validated.
ALTER TABLE projects ADD CONSTRAINT ck_projects_url_scheme CHECK (url IS NULL OR url ~* '^https?://') NOT VALID;

CREATE INDEX ix_projects_profile_status ON projects (profile_id, status);
CREATE INDEX ix_projects_profile_featured ON projects (profile_id) WHERE is_featured;

CREATE TABLE project_skills (
    project_id  UUID NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    skill_id    UUID NOT NULL REFERENCES skills(id) ON DELETE RESTRICT,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (project_id, skill_id)
);
CREATE INDEX ix_project_skills_skill_id ON project_skills (skill_id);

-- ---------------------------------------------------------------------------
-- certifications
-- ---------------------------------------------------------------------------
-- is_verified is only ever set by the user explicitly ("I checked it with the issuer").
-- Entering a credential URL does NOT verify anything.
ALTER TABLE certifications
    ADD COLUMN is_verified        BOOLEAN NOT NULL DEFAULT FALSE,
    ADD COLUMN verified_at        TIMESTAMPTZ,
    ADD COLUMN verification_note  VARCHAR(300);

ALTER TABLE certifications
    ADD CONSTRAINT ck_certifications_verified_at CHECK (is_verified = (verified_at IS NOT NULL));
ALTER TABLE certifications
    ADD CONSTRAINT ck_certifications_credential_url_scheme CHECK (credential_url IS NULL OR credential_url ~* '^https?://') NOT VALID;

CREATE INDEX ix_certifications_profile_expiry ON certifications (profile_id, expiry_date);

CREATE TABLE certification_skills (
    certification_id  UUID NOT NULL REFERENCES certifications(id) ON DELETE CASCADE,
    skill_id          UUID NOT NULL REFERENCES skills(id) ON DELETE RESTRICT,
    created_at        TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (certification_id, skill_id)
);
CREATE INDEX ix_certification_skills_skill_id ON certification_skills (skill_id);
