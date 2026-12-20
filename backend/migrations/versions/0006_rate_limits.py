"""Persistent rate limits (survive restarts, shared across workers).

Additive and reversible. DDL lives in sql/0006_rate_limits.{up,down}.sql (same convention as 0001–0005).

Revision ID: 0006_rate_limits
Revises: 0005_jobpilot
Create Date: 2026-12-20
"""

from __future__ import annotations

from pathlib import Path

from alembic import op

revision = "0006_rate_limits"
down_revision = "0005_jobpilot"
branch_labels = None
depends_on = None

_SQL_DIR = Path(__file__).parent / "sql"


def _run(filename: str) -> None:
    sql = (_SQL_DIR / filename).read_text(encoding="utf-8")
    op.get_bind().exec_driver_sql(sql, execution_options={"no_parameters": True})


def upgrade() -> None:
    _run("0006_rate_limits.up.sql")


def downgrade() -> None:
    _run("0006_rate_limits.down.sql")
