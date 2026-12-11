"""JobPilot: saved/withdrawn pipeline statuses and Gmail OAuth state.

Additive and reversible. DDL lives in sql/0005_jobpilot.{up,down}.sql (same convention as 0001–0003).

Revision ID: 0005_jobpilot
Revises: 0004_interview_prep
Create Date: 2026-12-05
"""

from __future__ import annotations

from pathlib import Path

from alembic import op

revision = "0005_jobpilot"
down_revision = "0004_interview_prep"
branch_labels = None
depends_on = None

_SQL_DIR = Path(__file__).parent / "sql"


def _run(filename: str) -> None:
    sql = (_SQL_DIR / filename).read_text(encoding="utf-8")
    op.get_bind().exec_driver_sql(sql, execution_options={"no_parameters": True})


def upgrade() -> None:
    _run("0005_jobpilot.up.sql")


def downgrade() -> None:
    _run("0005_jobpilot.down.sql")
