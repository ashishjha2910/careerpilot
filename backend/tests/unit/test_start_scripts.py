"""scripts/start.sh and stop.sh (used by the Windows double-click launchers), run against a fake `docker`."""

import os
import shutil
import stat
import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[3]
pytestmark = pytest.mark.skipif(shutil.which("bash") is None, reason="needs bash")

FAKE_DOCKER = r"""#!/usr/bin/env bash
echo "$*" >> "$DOCKER_LOG"
case "$*" in
  info) exit 0 ;;
  "compose up -d") exit 0 ;;
  "compose stop") exit 0 ;;
  *"exec -T backend"*) [ "$BACKEND_READY" = 1 ] ;;
  *"exec -T frontend"*) [ "$FRONTEND_READY" = 1 ] ;;
  *) echo "unexpected: $*" >&2; exit 3 ;;
esac
"""


@pytest.fixture()
def env(tmp_path):
    root = tmp_path / "repo"
    shutil.copytree(REPO / "scripts", root / "scripts")
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    docker = bin_dir / "docker"
    docker.write_text(FAKE_DOCKER)
    docker.chmod(docker.stat().st_mode | stat.S_IEXEC)
    e = {**os.environ, "PATH": f"{bin_dir}:/usr/bin:/bin", "DOCKER_LOG": str(tmp_path / "docker.log"),
         "BACKEND_READY": "1", "FRONTEND_READY": "1", "START_WAIT_TRIES": "3", "START_WAIT_PAUSE": "0"}
    return root, e, tmp_path


def run(root, env, script):
    return subprocess.run(["bash", f"scripts/{script}"], cwd=root, env=env, capture_output=True, text=True, timeout=60)


def test_start_brings_the_stack_up_and_reports_ready(env):
    root, e, tmp = env
    r = run(root, e, "start.sh")
    assert r.returncode == 0, r.stdout + r.stderr
    assert "ready: http://localhost:5173" in r.stdout
    calls = (tmp / "docker.log").read_text()
    assert "compose up -d" in calls and "compose down" not in calls  # never removes data


def test_start_fails_clearly_when_the_app_never_gets_ready(env):
    root, e, _ = env
    e["BACKEND_READY"] = "0"
    r = run(root, e, "start.sh")
    assert r.returncode == 1 and "docker compose logs" in r.stdout


def test_start_explains_when_docker_is_missing(env, tmp_path):
    root, e, _ = env
    empty = tmp_path / "nobin"
    empty.mkdir()
    e["PATH"] = f"{empty}:/usr/bin:/bin" if not Path("/usr/bin/docker").exists() else str(empty)
    r = subprocess.run(["/bin/bash", "scripts/start.sh"], cwd=root, env=e, capture_output=True, text=True, timeout=60)
    assert r.returncode == 1 and "Docker isn't installed" in r.stdout


def test_stop_keeps_data(env):
    root, e, tmp = env
    r = run(root, e, "stop.sh")
    assert r.returncode == 0 and "data is kept" in r.stdout
    assert (tmp / "docker.log").read_text().strip() == "compose stop"


def test_windows_launchers_use_crlf_and_safe_paths():
    for name in ("Start CareerPilot.cmd", "Stop CareerPilot.cmd"):
        raw = (REPO / name).read_bytes()
        assert b"\r\n" in raw and b"\n" not in raw.replace(b"\r\n", b"")  # batch files break with bare LF
        assert b'--cd "%~dp0."' in raw  # a trailing backslash before the quote would escape it
    start = (REPO / "Start CareerPilot.cmd").read_bytes()
    # WSL shuts down (taking Docker with it) once no WSL program is running, so the launcher must stay attached.
    assert start.rstrip().endswith(b"bash scripts/keepalive.sh")
    assert start.index(b"scripts/start.sh") < start.index(b"http://localhost:5173") < start.index(b"keepalive.sh")
