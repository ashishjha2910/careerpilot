---
title: Python fundamentals
summary: The Python you need for automation and backend work — data types, control flow, functions, files, errors, modules and virtual environments.
minutes: 90
match: Python fundamentals | Python
---

## Why it matters

Python is the default language for infrastructure automation, security tooling and many backends. You don't need advanced tricks; you need to read and write clear scripts that handle errors and data correctly.

## Running Python

```bash
python3 --version
python3                      # interactive shell (exit with Ctrl+D)
python3 script.py arg1       # run a file
python3 -m venv .venv        # create a virtual environment for a project
source .venv/bin/activate    # use it (Windows PowerShell: .venv\Scripts\Activate.ps1)
pip install requests         # installs into the venv only
pip freeze > requirements.txt
```

Always use a **virtual environment** per project so dependencies don't clash, and record them in `requirements.txt` (or `pyproject.toml`).

## Core data types

```python
name = "web-01"                 # str
port = 443                      # int
ratio = 0.92                    # float
enabled = True                  # bool
nothing = None                  # None

hosts = ["web-01", "web-02"]    # list: ordered, changeable
pair = ("10.0.0.5", 22)         # tuple: ordered, fixed
seen = {"web-01", "web-02"}     # set: unique items, fast membership tests
server = {"name": "web-01", "ip": "10.0.0.5", "ports": [22, 443]}   # dict: key -> value
```

Useful operations:

```python
f"{name}:{port}"                 # f-string formatting -> "web-01:443"
name.upper(), name.split("-")    # "WEB-01", ["web", "01"]
hosts.append("web-03"); len(hosts)
"web-01" in seen                 # True
server["ip"]; server.get("dns", "none")   # KeyError vs default value
for key, value in server.items(): print(key, value)
```

## Control flow

```python
status = 503
if status >= 500:
    print("server error")
elif status >= 400:
    print("client error")
else:
    print("ok")

for host in hosts:
    print(host)

for i, host in enumerate(hosts, start=1):
    print(i, host)

while retries > 0:
    retries -= 1
```

**Comprehensions** build lists and dicts in one readable line:

```python
errors = [line for line in lines if "ERROR" in line]
by_name = {s["name"]: s["ip"] for s in servers}
```

Python uses **indentation** (4 spaces) to define blocks. Mixing tabs and spaces causes errors.

## Functions

```python
def check_port(host: str, port: int = 443, timeout: float = 3.0) -> bool:
    """Return True if a TCP connection to host:port succeeds."""
    import socket
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except OSError:
        return False

check_port("example.com")            # positional
check_port("example.com", port=80)   # keyword argument
```

Type hints (`host: str`, `-> bool`) don't change behaviour, but they document intent and let tools catch mistakes. Docstrings explain what a function does.

## Files and JSON

```python
from pathlib import Path
import json

text = Path("hosts.txt").read_text().splitlines()

with open("report.csv", "w", encoding="utf-8") as f:     # 'with' closes the file automatically
    f.write("host,status\n")

data = json.loads('{"name": "web-01", "ports": [22, 443]}')   # str -> dict
Path("out.json").write_text(json.dumps(data, indent=2))       # dict -> str
```

## Errors and exceptions

```python
try:
    value = int(user_input)
except ValueError:
    print("Not a number")
else:
    print("Parsed", value)
finally:
    print("Always runs")

raise ValueError("port must be 1-65535")      # signal a problem yourself
```

Catch the **specific** exception you expect. A bare `except:` hides bugs, including Ctrl+C.

## Modules and the standard library

```python
import os, sys, time, datetime, subprocess, socket, ipaddress, argparse, logging, csv, re
from collections import Counter
```

Highlights for ops work: `argparse` (command-line options), `subprocess.run([...], check=True, capture_output=True, text=True)` (run commands safely — pass a list, not a shell string), `ipaddress`, `socket`, `ssl`, `concurrent.futures` (run checks in parallel).

Structure scripts so they can be imported and tested:

```python
def main() -> int:
    ...
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
```

## Commands to try

```bash
mkdir -p ~/py-lab && cd ~/py-lab && python3 -m venv .venv && source .venv/bin/activate
cat > portcheck.py <<'EOF'
import argparse
import socket
from concurrent.futures import ThreadPoolExecutor


def check(target: str, timeout: float = 3.0) -> tuple[str, bool]:
    host, _, port = target.partition(":")
    try:
        with socket.create_connection((host, int(port or 443)), timeout=timeout):
            return target, True
    except (OSError, ValueError):
        return target, False


def main() -> int:
    parser = argparse.ArgumentParser(description="Check TCP ports in parallel")
    parser.add_argument("targets", nargs="+", help="host:port, port defaults to 443")
    args = parser.parse_args()
    with ThreadPoolExecutor(max_workers=10) as pool:
        results = list(pool.map(check, args.targets))
    for target, ok in results:
        print(f"{'OPEN  ' if ok else 'CLOSED'} {target}")
    return 0 if all(ok for _, ok in results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
EOF
python3 portcheck.py example.com example.com:80 example.com:22; echo "exit=$?"
```

## Common mistakes

- Installing packages globally with `sudo pip`, breaking system tools. Use a venv.
- Mutable default arguments: `def f(items=[])` shares one list across calls. Use `items=None` and create the list inside.
- Building shell commands with string concatenation and `shell=True` (command injection). Pass a list to `subprocess.run`.
- Catching every exception silently, so failures look like success.

## Self-check quiz

**Q1. When would you use a set instead of a list?**

> **Answer:** When you need unique items or fast membership checks (`x in items`), for example tracking IPs you've already seen. Lists keep order and allow duplicates.

**Q2. What's the difference between `d["key"]` and `d.get("key")`?**

> **Answer:** `d["key"]` raises `KeyError` if the key is missing; `d.get("key")` returns `None` (or a default you pass) instead.

**Q3. Why use `with open(...) as f:`?**

> **Answer:** The context manager closes the file automatically, even if an exception occurs inside the block.

**Q4. What does `if __name__ == "__main__":` do?**

> **Answer:** The code under it runs only when the file is executed directly, not when it's imported as a module, so functions can be reused and tested without side effects.

**Q5. Why is `subprocess.run(["ping", "-c", "1", host])` safer than `subprocess.run(f"ping -c 1 {host}", shell=True)`?**

> **Answer:** With a list and no shell, `host` is passed as a single argument and can't inject extra shell commands such as `; rm -rf ~`.

## Interview questions

**What's the difference between a list and a tuple?**

> **Answer:** Both are ordered sequences. Lists are mutable (you can add, remove and change items); tuples are immutable, so they're hashable (usable as dict keys or set members) when their contents are, and they signal fixed data such as `(host, port)` pairs.

**How do you manage dependencies in a Python project?**

> **Answer:** Create a virtual environment per project, install packages with pip inside it, and pin them in `requirements.txt` or `pyproject.toml` (with a lock file where possible) so builds are reproducible. In CI and Docker, install from the pinned file.

**How would you speed up a script that checks 500 servers one at a time?**

> **Answer:** The work is network I/O-bound, so run checks concurrently with `concurrent.futures.ThreadPoolExecutor` or `asyncio`, using timeouts and a sensible worker limit so I don't overload the network or targets. Then aggregate results and report failures.

**What are Python exceptions and how should you handle them?**

> **Answer:** Exceptions signal errors at runtime. Handle the specific ones you expect and can recover from, close to where they happen, with `try/except`; log useful context; let unexpected ones propagate (or catch at the top level to log and exit non-zero). Use `finally` or context managers for cleanup.
