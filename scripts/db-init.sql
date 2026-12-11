-- Runs once, when the Postgres volume is first created. A separate database for automated tests
-- (the integration tests wipe it on every run, so it must never be your real database).
CREATE DATABASE jobpilot_test;
