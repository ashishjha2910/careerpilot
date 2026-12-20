"""Renumber repeated roadmap positions (data only; the visible order is unchanged).

Data only; downgrade is a no-op. DDL lives in sql/0007_renumber_positions.{up,down}.sql (same convention as 0001–0006).

Revision ID: 0007_renumber_positions
Revises: 0006_rate_limits
Create Date: 2026-12-20
"""

from __future__ import annotations

from pathlib import Path

from alembic import op

revision = "0007_renumber_positions"
down_revision = "0006_rate_limits"
branch_labels = None
depends_on = None

_SQL_DIR = Path(__file__).parent / "sql"


def _run(filename: str) -> None:
    sql = (_SQL_DIR / filename).read_text(encoding="utf-8")
    op.get_bind().exec_driver_sql(sql, execution_options={"no_parameters": True})


def upgrade() -> None:
    _run("0007_renumber_positions.up.sql")


def downgrade() -> None:
    _run("0007_renumber_positions.down.sql")
