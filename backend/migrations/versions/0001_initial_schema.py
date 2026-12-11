"""Initial schema: auth, profile, skills, integrations, jobs, matches, resumes, applications, audit.

The DDL lives in sql/0001_initial_schema.{up,down}.sql so it can be reviewed (and applied with
psql if ever needed) as plain SQL. Later revisions use normal Alembic operations.

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-11-24
"""

from __future__ import annotations

from pathlib import Path

from alembic import op

revision = "0001_initial_schema"
down_revision = None
branch_labels = None
depends_on = None

_SQL_DIR = Path(__file__).parent / "sql"


def _run(filename: str) -> None:
    sql = (_SQL_DIR / filename).read_text(encoding="utf-8")
    # no_parameters=True makes SQLAlchemy call cursor.execute(sql) with no parameter collection,
    # so psycopg sends the whole multi-statement script via the simple query protocol and does
    # not treat the "%I" in format() calls as a placeholder.
    op.get_bind().exec_driver_sql(sql, execution_options={"no_parameters": True})


def upgrade() -> None:
    _run("0001_initial_schema.up.sql")


def downgrade() -> None:
    _run("0001_initial_schema.down.sql")
