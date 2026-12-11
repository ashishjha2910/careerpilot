"""Projects & Certifications: extend the profile tables, link them to the skills catalogue.

Additive and reversible. DDL lives in sql/0003_projects_certifications.{up,down}.sql (same convention as 0001/0002).

Revision ID: 0003_projects_certifications
Revises: 0002_careerpilot_learning
Create Date: 2026-11-29
"""

from __future__ import annotations

from pathlib import Path

from alembic import op

revision = "0003_projects_certifications"
down_revision = "0002_careerpilot_learning"
branch_labels = None
depends_on = None

_SQL_DIR = Path(__file__).parent / "sql"


def _run(filename: str) -> None:
    sql = (_SQL_DIR / filename).read_text(encoding="utf-8")
    op.get_bind().exec_driver_sql(sql, execution_options={"no_parameters": True})


def upgrade() -> None:
    _run("0003_projects_certifications.up.sql")


def downgrade() -> None:
    _run("0003_projects_certifications.down.sql")
