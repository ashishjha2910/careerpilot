-- Reverts 0004_interview_prep. Only drops the four interview tables created by the upgrade;
-- nothing that existed before Step 6 is touched.
DROP TABLE IF EXISTS interview_bookmarks;
DROP TABLE IF EXISTS interview_attempts;
DROP TABLE IF EXISTS interview_sessions;
DROP TABLE IF EXISTS interview_questions;
