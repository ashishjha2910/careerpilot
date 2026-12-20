"""scripts/backup.sh and scripts/restore.sh, run for real against a fake `docker` command.

The fake stands in for `docker compose exec db pg_dump / pg_restore`, so these tests check the scripts'
own logic: optional encryption, verifying before deleting plain files, decrypting on restore, refusing a
wrong passphrase and always removing decrypted temporary files.
"""

import os
import shutil
import stat
import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[3]
pytestmark = pytest.mark.skipif(shutil.which("bash") is None or shutil.which("openssl") is None,
                                reason="needs bash and openssl")

FAKE_DOCKER = r"""#!/usr/bin/env bash
args="$*"
case "$args" in
  "compose ps --status running --services") echo db; echo backend ;;
  *"pg_dump"*) printf 'PGDMP fake dump: %s\n' "$FAKE_DB_CONTENT" ;;
  *"pg_restore --list"*) content="$(cat)"; [[ "$content" == PGDMP* ]] || { echo "not a dump" >&2; exit 1; } ;;
  *"pg_restore -U"*) cat > "$FAKE_RESTORED" ;;
  "compose stop backend"|"compose start backend") : ;;
  *) echo "unexpected docker call: $args" >&2; exit 3 ;;
esac
"""


@pytest.fixture()
def repo(tmp_path):
    root = tmp_path / "repo"
    shutil.copytree(REPO / "scripts", root / "scripts")
    (root / "storage").mkdir()
    (root / "storage" / "resume.pdf").write_text("my resume")
    (root / ".env").write_text("POSTGRES_USER=jobpilot\nPOSTGRES_DB=jobpilot\n")
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    docker = bin_dir / "docker"
    docker.write_text(FAKE_DOCKER)
    docker.chmod(docker.stat().st_mode | stat.S_IEXEC)
    tmp = tmp_path / "tmp"
    tmp.mkdir()
    env = {**os.environ, "PATH": f"{bin_dir}:{os.environ['PATH']}", "FAKE_DB_CONTENT": "secret personal data",
           "FAKE_RESTORED": str(tmp_path / "restored.dump"), "TMPDIR": str(tmp)}
    env.pop("BACKUP_PASSPHRASE", None)
    return root, env, tmp_path


def run(root, env, script, *args, stdin=""):
    return subprocess.run(["bash", f"scripts/{script}", *args], cwd=root, env=env, input=stdin,
                          capture_output=True, text=True, timeout=60)


def test_plain_backup_still_works(repo):
    root, env, _ = repo
    r = run(root, env, "backup.sh")
    assert r.returncode == 0, r.stderr
    names = sorted(p.name for p in (root / "backups").iterdir())
    assert len(names) == 2 and names[0].endswith(".dump") and names[1].endswith(".storage.tar.gz")


def test_encrypted_backup_leaves_no_plain_copies(repo):
    root, env, _ = repo
    env["BACKUP_PASSPHRASE"] = "correct horse battery staple"
    r = run(root, env, "backup.sh")
    assert r.returncode == 0, r.stderr
    files = sorted((root / "backups").iterdir())
    assert [p.suffix for p in files] == [".enc", ".enc"]
    for f in files:
        assert b"secret personal data" not in f.read_bytes() and b"my resume" not in f.read_bytes()
        assert stat.S_IMODE(f.stat().st_mode) == 0o600
    dump = next(f for f in files if f.name.endswith(".dump.enc"))
    plain = subprocess.run(["openssl", "enc", "-d", "-aes-256-cbc", "-pbkdf2", "-iter", "600000", "-pass", "env:BACKUP_PASSPHRASE",
                            "-in", str(dump)], env=env, capture_output=True, check=True).stdout
    assert plain.startswith(b"PGDMP") and b"secret personal data" in plain


def test_short_passphrase_is_refused(repo):
    root, env, _ = repo
    env["BACKUP_PASSPHRASE"] = "short"
    r = run(root, env, "backup.sh")
    assert r.returncode != 0 and "12 characters" in r.stderr
    assert not (root / "backups").exists() or not any((root / "backups").iterdir())


def test_restore_encrypted_backup(repo):
    root, env, tmp_path = repo
    env["BACKUP_PASSPHRASE"] = "correct horse battery staple"
    assert run(root, env, "backup.sh").returncode == 0
    dump = next(p for p in (root / "backups").iterdir() if p.name.endswith(".dump.enc"))
    (root / "storage" / "resume.pdf").write_text("changed later")
    r = run(root, env, "restore.sh", str(dump.relative_to(root)), stdin="RESTORE\n")
    assert r.returncode == 0, r.stderr
    assert (tmp_path / "restored.dump").read_text().startswith("PGDMP fake dump: secret personal data")
    assert (root / "storage" / "resume.pdf").read_text() == "my resume"
    assert not list((tmp_path / "tmp").glob("careerpilot-restore.*"))  # decrypted copies removed


def test_restore_with_wrong_passphrase_changes_nothing(repo):
    root, env, tmp_path = repo
    env["BACKUP_PASSPHRASE"] = "correct horse battery staple"
    assert run(root, env, "backup.sh").returncode == 0
    dump = next(p for p in (root / "backups").iterdir() if p.name.endswith(".dump.enc"))
    env["BACKUP_PASSPHRASE"] = "wrong passphrase entirely"
    r = run(root, env, "restore.sh", str(dump.relative_to(root)), stdin="RESTORE\n")
    assert r.returncode != 0 and "Couldn't decrypt" in r.stderr
    assert not (tmp_path / "restored.dump").exists()
    assert not list((tmp_path / "tmp").glob("careerpilot-restore.*"))
