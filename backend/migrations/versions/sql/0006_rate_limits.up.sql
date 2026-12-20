-- CareerPilot: persistent rate limits.
-- Additive: one table that records rate-limited attempts (sign-in, page import, Gmail sync, AI calls) so
-- limits survive a backend restart and are shared by every worker process. Rows older than the longest
-- window are pruned on use; nothing here is personal data beyond the key (e.g. "login:203.0.113.7").

CREATE TABLE rate_limit_hits (
    id        BIGSERIAL PRIMARY KEY,
    bucket    TEXT NOT NULL CHECK (char_length(bucket) BETWEEN 1 AND 40),
    key       TEXT NOT NULL CHECK (char_length(key) BETWEEN 1 AND 200),
    hit_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX ix_rate_limit_hits_bucket_key_hit_at ON rate_limit_hits (bucket, key, hit_at);
