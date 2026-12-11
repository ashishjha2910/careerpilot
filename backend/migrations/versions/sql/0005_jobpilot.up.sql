-- CareerPilot Step 7: JobPilot job search.
-- Additive: two new pipeline statuses and one table for Gmail OAuth state. Existing rows are unchanged.
--
-- saved      the user bookmarked a job to come back to (no application yet)
-- withdrawn  the user withdrew an application themselves
-- Applications still only reach applied / interview / offer_received through "Mark as applied" (the
-- applied_at CHECK from 0001 stays). CareerPilot never submits applications.

ALTER TABLE jobs DROP CONSTRAINT ck_jobs_status;
ALTER TABLE jobs ADD CONSTRAINT ck_jobs_status CHECK (status IN (
    'discovered', 'analyzing', 'recommended', 'saved', 'resume_ready', 'awaiting_approval',
    'applied', 'interview', 'rejected', 'on_hold', 'offer_received', 'withdrawn'
));

ALTER TABLE applications DROP CONSTRAINT ck_applications_status;
ALTER TABLE applications ADD CONSTRAINT ck_applications_status CHECK (status IN (
    'discovered', 'analyzing', 'recommended', 'saved', 'resume_ready', 'awaiting_approval',
    'applied', 'interview', 'rejected', 'on_hold', 'offer_received', 'withdrawn'
));

-- One pending Google sign-in per row. Only a hash of the state is stored; the PKCE verifier is encrypted
-- with TOKEN_ENCRYPTION_KEY. Rows expire after 10 minutes and are deleted when used.
CREATE TABLE oauth_states (
    id                      UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id                 UUID NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    provider                VARCHAR(20) NOT NULL DEFAULT 'google',
    state_hash              CHAR(64) NOT NULL,
    encrypted_code_verifier BYTEA NOT NULL,
    expires_at              TIMESTAMPTZ NOT NULL,
    created_at              TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT uq_oauth_states_state_hash UNIQUE (state_hash),
    CONSTRAINT ck_oauth_states_provider CHECK (provider IN ('google')),
    CONSTRAINT ck_oauth_states_expiry CHECK (expires_at > created_at)
);
CREATE INDEX ix_oauth_states_user ON oauth_states (user_id);

-- Supports the job inventory's default sort (best match first) and status filters.
CREATE INDEX IF NOT EXISTS ix_job_matches_job_id ON job_matches (job_id);
CREATE INDEX IF NOT EXISTS ix_applications_user_updated ON applications (user_id, updated_at DESC);
