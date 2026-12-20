-- Reverts 0006_rate_limits. Limits fall back to in-memory counting.
DROP TABLE IF EXISTS rate_limit_hits;
