-- Reverts 0005_jobpilot. The two statuses added by the upgrade don't exist before it, so rows using them
-- are mapped back first (saved -> discovered, withdrawn -> on_hold); no rows are deleted.
DROP INDEX IF EXISTS ix_applications_user_updated;
DROP INDEX IF EXISTS ix_job_matches_job_id;
DROP TABLE IF EXISTS oauth_states;

UPDATE jobs SET status = 'discovered' WHERE status = 'saved';
UPDATE jobs SET status = 'on_hold' WHERE status = 'withdrawn';
UPDATE applications SET status = 'discovered' WHERE status = 'saved';
UPDATE applications SET status = 'on_hold' WHERE status = 'withdrawn';

ALTER TABLE jobs DROP CONSTRAINT ck_jobs_status;
ALTER TABLE jobs ADD CONSTRAINT ck_jobs_status CHECK (status IN (
    'discovered', 'analyzing', 'recommended', 'resume_ready', 'awaiting_approval',
    'applied', 'interview', 'rejected', 'on_hold', 'offer_received'
));
ALTER TABLE applications DROP CONSTRAINT ck_applications_status;
ALTER TABLE applications ADD CONSTRAINT ck_applications_status CHECK (status IN (
    'discovered', 'analyzing', 'recommended', 'resume_ready', 'awaiting_approval',
    'applied', 'interview', 'rejected', 'on_hold', 'offer_received'
));
