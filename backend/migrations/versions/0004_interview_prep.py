"""Interview Preparation: question catalogue, practice sessions, attempts and bookmarks.

Additive and reversible. DDL lives in sql/0004_interview_prep.{up,down}.sql (same convention as 0001–0003).

Revision ID: 0004_interview_prep
Revises: 0003_projects_certifications
Create Date: 2026-11-29
"""

from __future__ import annotations

from pathlib import Path

from alembic import op

revision = "0004_interview_prep"
down_revision = "0003_projects_certifications"
branch_labels = None
depends_on = None

_SQL_DIR = Path(__file__).parent / "sql"


def _run(filename: str) -> None:
    sql = (_SQL_DIR / filename).read_text(encoding="utf-8")
    op.get_bind().exec_driver_sql(sql, execution_options={"no_parameters": True})


def upgrade() -> None:
    _run("0004_interview_prep.up.sql")


def downgrade() -> None:
    _run("0004_interview_prep.down.sql")
