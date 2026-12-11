DROP TABLE IF EXISTS certification_skills;
DROP INDEX IF EXISTS ix_certifications_profile_expiry;
ALTER TABLE certifications
    DROP CONSTRAINT IF EXISTS ck_certifications_credential_url_scheme,
    DROP CONSTRAINT IF EXISTS ck_certifications_verified_at,
    DROP COLUMN IF EXISTS verification_note,
    DROP COLUMN IF EXISTS verified_at,
    DROP COLUMN IF EXISTS is_verified;

DROP TABLE IF EXISTS project_skills;
DROP INDEX IF EXISTS ix_projects_profile_featured;
DROP INDEX IF EXISTS ix_projects_profile_status;
ALTER TABLE projects
    DROP CONSTRAINT IF EXISTS ck_projects_url_scheme,
    DROP CONSTRAINT IF EXISTS ck_projects_documentation_url_scheme,
    DROP CONSTRAINT IF EXISTS ck_projects_demo_url_scheme,
    DROP CONSTRAINT IF EXISTS ck_projects_planning_not_completed,
    DROP CONSTRAINT IF EXISTS ck_projects_category,
    DROP CONSTRAINT IF EXISTS ck_projects_status,
    DROP COLUMN IF EXISTS documentation_url,
    DROP COLUMN IF EXISTS demo_url,
    DROP COLUMN IF EXISTS outcomes,
    DROP COLUMN IF EXISTS is_featured,
    DROP COLUMN IF EXISTS status,
    DROP COLUMN IF EXISTS category,
    DROP COLUMN IF EXISTS solution,
    DROP COLUMN IF EXISTS problem_statement;
