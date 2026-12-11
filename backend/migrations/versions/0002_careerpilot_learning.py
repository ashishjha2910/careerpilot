"""CareerPilot: career goals, learning roadmaps, learning resources, study sessions.

Additive migration. DDL lives in sql/0002_careerpilot_learning.{up,down}.sql (same convention as 0001).

Revision ID: 0002_careerpilot_learning
Revises: 0001_initial_schema
Create Date: 2026-11-29
"""

from __future__ import annotations

from pathlib import Path

from alembic import op

revision = "0002_careerpilot_learning"
down_revision = "0001_initial_schema"
branch_labels = None
depends_on = None

_SQL_DIR = Path(__file__).parent / "sql"


def _run(filename: str) -> None:
    sql = (_SQL_DIR / filename).read_text(encoding="utf-8")
    op.get_bind().exec_driver_sql(sql, execution_options={"no_parameters": True})


def upgrade() -> None:
    _run("0002_careerpilot_learning.up.sql")


def downgrade() -> None:
    _run("0002_careerpilot_learning.down.sql")
