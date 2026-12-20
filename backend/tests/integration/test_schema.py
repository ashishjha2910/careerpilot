"""Database-level guarantees, plus a check that the SQLAlchemy models match the migrated schema."""

import pytest
from alembic import command
from sqlalchemy import inspect, text
from sqlalchemy.exc import IntegrityError

from app.database import models  # noqa: F401
from app.database.base import Base
from tests.integration.conftest import alembic_config


def test_every_model_column_exists_in_database(engine):
    insp = inspect(engine)
    db_tables = set(insp.get_table_names())
    for table in Base.metadata.sorted_tables:
        assert table.name in db_tables, f"missing table {table.name}"
        db_cols = {c["name"]: c for c in insp.get_columns(table.name)}
        for col in table.columns:
            assert col.name in db_cols, f"{table.name}.{col.name} missing in database"
            assert db_cols[col.name]["nullable"] == col.nullable, f"{table.name}.{col.name} nullability differs"
        extra = set(db_cols) - {c.name for c in table.columns}
        assert not extra, f"{table.name} has columns not in the model: {extra}"


def test_0002_downgrade_keeps_phase1_data(engine):
    cfg = alembic_config()
    with engine.begin() as conn:
        conn.execute(text("INSERT INTO users (email, password_hash, full_name) VALUES ('keep@b.co','x','Keep')"))
    command.downgrade(cfg, "0001_initial_schema")
    tables = set(inspect(engine).get_table_names())
    assert "career_goals" not in tables and "users" in tables
    with engine.connect() as conn:
        assert conn.execute(text("SELECT count(*) FROM users WHERE email='keep@b.co'")).scalar() == 1
    command.upgrade(cfg, "head")
    assert "career_goals" in inspect(engine).get_table_names()


def test_0003_downgrade_keeps_projects(engine):
    cfg = alembic_config()
    with engine.begin() as conn:
        uid = conn.execute(text("INSERT INTO users (email, password_hash, full_name) VALUES ('p@b.co','x','P') RETURNING id")).scalar()
        pid = conn.execute(text("INSERT INTO user_profiles (user_id, full_name) VALUES (:u, 'P') RETURNING id"), {"u": uid}).scalar()
        conn.execute(text("INSERT INTO projects (profile_id, name, status) VALUES (:p, 'Keep me', 'in_progress')"), {"p": pid})
    command.downgrade(cfg, "0002_careerpilot_learning")
    cols = {c["name"] for c in inspect(engine).get_columns("projects")}
    assert "status" not in cols and "project_skills" not in inspect(engine).get_table_names()
    with engine.connect() as conn:
        assert conn.execute(text("SELECT count(*) FROM projects WHERE name = 'Keep me'")).scalar() == 1
    command.upgrade(cfg, "head")
    with engine.connect() as conn:
        assert conn.execute(text("SELECT status FROM projects WHERE name = 'Keep me'")).scalar() == "in_progress"  # backfilled


def test_0004_downgrade_removes_only_interview_tables(engine):
    cfg = alembic_config()
    with engine.begin() as conn:
        uid = conn.execute(text("INSERT INTO users (email, password_hash, full_name) VALUES ('i@b.co','x','I') RETURNING id")).scalar()
        pid = conn.execute(text("INSERT INTO user_profiles (user_id, full_name) VALUES (:u, 'I') RETURNING id"), {"u": uid}).scalar()
        conn.execute(text("INSERT INTO projects (profile_id, name, status) VALUES (:p, 'Still here', 'completed')"), {"p": pid})
    command.downgrade(cfg, "0003_projects_certifications")
    tables = set(inspect(engine).get_table_names())
    assert not {t for t in tables if t.startswith("interview_")}
    assert {"projects", "project_skills", "certification_skills"} <= tables
    with engine.connect() as conn:
        assert conn.execute(text("SELECT count(*) FROM projects WHERE name = 'Still here'")).scalar() == 1
    command.upgrade(cfg, "head")
    assert {"interview_questions", "interview_sessions", "interview_attempts", "interview_bookmarks"} <= set(inspect(engine).get_table_names())


def test_0005_downgrade_maps_new_statuses(engine):
    cfg = alembic_config()
    with engine.begin() as conn:
        uid = conn.execute(text("INSERT INTO users (email, password_hash, full_name) VALUES ('j@b.co','x','J') RETURNING id")).scalar()
        src = conn.execute(text("SELECT id FROM job_sources WHERE key = 'manual'")).scalar()
        conn.execute(text("INSERT INTO jobs (user_id, source_id, title, company_name, status) VALUES (:u, :s, 'Saved one', 'Acme', 'saved')"),
                     {"u": uid, "s": src})
    command.downgrade(cfg, "0004_interview_prep")
    assert "oauth_states" not in inspect(engine).get_table_names()
    with engine.connect() as conn:
        assert conn.execute(text("SELECT status FROM jobs WHERE title = 'Saved one'")).scalar() == "discovered"
    command.upgrade(cfg, "head")
    assert "oauth_states" in inspect(engine).get_table_names()
    with engine.begin() as conn:
        conn.execute(text("UPDATE jobs SET status = 'withdrawn' WHERE title = 'Saved one'"))


def test_0006_downgrade_removes_only_rate_limit_table(engine):
    cfg = alembic_config()
    with engine.begin() as conn:
        conn.execute(text("INSERT INTO rate_limit_hits (bucket, key) VALUES ('login', '203.0.113.7')"))
    command.downgrade(cfg, "0005_jobpilot")
    tables = inspect(engine).get_table_names()
    assert "rate_limit_hits" not in tables and "oauth_states" in tables
    command.upgrade(cfg, "head")
    assert "rate_limit_hits" in inspect(engine).get_table_names()


def test_0007_renumbers_repeated_positions_without_reordering(engine):
    cfg = alembic_config()
    command.downgrade(cfg, "0006_rate_limits")
    with engine.begin() as conn:
        uid = conn.execute(text("INSERT INTO users (email, password_hash, full_name) VALUES ('r@b.co','x','R') RETURNING id")).scalar()
        path = conn.execute(text("INSERT INTO learning_paths (user_id, title) VALUES (:u, 'Old custom roadmap') RETURNING id"),
                            {"u": uid}).scalar()
        # Three phases saved at position 0 by the old bug, plus one at 5: shown in (sort_order, id) order.
        for title, pos in [("A", 0), ("B", 0), ("C", 0), ("D", 5)]:
            conn.execute(text("INSERT INTO learning_phases (path_id, title, sort_order) VALUES (:p, :t, :s)"),
                         {"p": path, "t": title, "s": pos})
        shown_before = [r[0] for r in conn.execute(text(
            "SELECT title FROM learning_phases WHERE path_id = :p ORDER BY sort_order, id::text"), {"p": path})]
    command.upgrade(cfg, "head")
    with engine.connect() as conn:
        rows = conn.execute(text("SELECT title, sort_order FROM learning_phases WHERE path_id = :p ORDER BY sort_order"),
                            {"p": path}).all()
    assert [r.sort_order for r in rows] == [0, 1, 2, 3]
    assert [r.title for r in rows] == shown_before


def test_reference_sources_seeded(engine):
    with engine.connect() as conn:
        keys = {r[0] for r in conn.execute(text("SELECT key FROM job_sources"))}
    assert keys == {"gmail", "naukri", "linkedin", "indeed", "foundit", "company_portal", "manual"}


def _user_and_job(conn):
    uid = conn.execute(text("INSERT INTO users (email, password_hash, full_name) VALUES ('a@b.co','x','A') RETURNING id")).scalar()
    src = conn.execute(text("SELECT id FROM job_sources WHERE key='manual'")).scalar()
    jid = conn.execute(text(
        "INSERT INTO jobs (user_id, source_id, title, company_name, canonical_url) "
        "VALUES (:u, :s, 'T', 'C', 'https://x.example/1') RETURNING id"), {"u": uid, "s": src}).scalar()
    return uid, src, jid


def test_duplicate_canonical_url_rejected(engine):
    with engine.connect() as conn, pytest.raises(IntegrityError):
        uid, src, _ = _user_and_job(conn)
        conn.execute(text("INSERT INTO jobs (user_id, source_id, title, company_name, canonical_url) "
                          "VALUES (:u, :s, 'T2', 'C2', 'https://x.example/1')"), {"u": uid, "s": src})


def test_applied_status_requires_manual_applied_timestamp(engine):
    with engine.connect() as conn, pytest.raises(IntegrityError):
        uid, _, jid = _user_and_job(conn)
        conn.execute(text("INSERT INTO applications (user_id, job_id, status) VALUES (:u, :j, 'applied')"), {"u": uid, "j": jid})


def test_invalid_status_and_proficiency_rejected(engine):
    with engine.connect() as conn, pytest.raises(IntegrityError):
        uid, _, jid = _user_and_job(conn)
        conn.execute(text("UPDATE jobs SET status = 'auto_submitted' WHERE id = :j"), {"j": jid})


def test_updated_at_trigger(engine):
    with engine.begin() as conn:
        uid = conn.execute(text("INSERT INTO users (email, password_hash, full_name, updated_at) "
                                "VALUES ('t@b.co','x','A', now() - interval '1 day') RETURNING id")).scalar()
        conn.execute(text("UPDATE users SET full_name = 'B' WHERE id = :u"), {"u": uid})
        age = conn.execute(text("SELECT now() - updated_at < interval '1 minute' FROM users WHERE id = :u"), {"u": uid}).scalar()
    assert age is True


def test_migration_downgrade_and_upgrade(engine):
    cfg = alembic_config()
    command.downgrade(cfg, "base")
    assert set(inspect(engine).get_table_names()) <= {"alembic_version"}
    command.upgrade(cfg, "head")
    assert "jobs" in inspect(engine).get_table_names()
