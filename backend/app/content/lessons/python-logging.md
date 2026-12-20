---
title: Logging and robust scripts
summary: Using Python's logging module properly, handling errors and exit codes, configuration, idempotency and dry runs, so scripts are safe to run in production.
minutes: 60
match: Logging and robust scripts | Logging and errors | Logging
---

## Why it matters

A script that works on your laptop is not the same as one you can schedule on a server. Production-ready scripts tell you what they did (logs), fail loudly and clearly (exceptions and exit codes), can be rerun safely (idempotency), and let you preview changes (dry run).

## print vs logging

`print` is fine for quick output. For anything that runs unattended, use the `logging` module: it adds timestamps and levels, can go to files or the journal, and can be turned up or down without editing code.

```python
import logging

log = logging.getLogger("dns_audit")       # one named logger per module

def main():
    logging.basicConfig(
        level=logging.INFO,                                      # show INFO and above
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )
    log.info("starting audit of %d domains", 42)                 # lazy formatting with %s/%d
    log.warning("domain %s has no AAAA record", "example.com")
    try:
        1 / 0
    except ZeroDivisionError:
        log.exception("calculation failed")                      # ERROR + full traceback
```

| Level | Use for |
| --- | --- |
| DEBUG | Detailed internals, off by default |
| INFO | Normal milestones: started, processed N items, finished |
| WARNING | Something unexpected but handled |
| ERROR | An operation failed |
| CRITICAL | The program can't continue |

Tips:

- Pass values as arguments (`log.info("host %s", host)`) rather than f-strings, so formatting only happens when the message is actually emitted.
- **Never log secrets**: tokens, passwords, full Authorization headers, personal data.
- For log pipelines (ELK, Loki, CloudWatch), **structured JSON logs** are easier to search: one JSON object per line with fields like `level`, `msg`, `host`, `duration_ms`.

## Exit codes

Schedulers, CI and shell scripts read the **exit code**: 0 = success, non-zero = failure.

```python
import sys

def main() -> int:
    failures = run_checks()
    return 1 if failures else 0

if __name__ == "__main__":
    sys.exit(main())
```

An uncaught exception exits with code 1 and prints a traceback — acceptable, but a clear log message plus a deliberate exit code is better.

## Configuration

Don't hard-code environments, paths or credentials:

```python
import argparse, os

parser = argparse.ArgumentParser()
parser.add_argument("--domains-file", required=True)
parser.add_argument("--dry-run", action="store_true", help="show what would change, change nothing")
parser.add_argument("-v", "--verbose", action="store_true")
args = parser.parse_args()

api_token = os.environ.get("API_TOKEN")
if not api_token:
    raise SystemExit("API_TOKEN is not set")
```

Order of precedence that most tools use: command-line flags > environment variables > config file > defaults.

## Robustness patterns

- **Validate inputs early** and fail with a helpful message.
- **Timeouts and retries** on every network call (see the REST API lesson).
- **Idempotency**: running twice should give the same result as running once. Check current state before changing it ("record already correct → skip").
- **Dry run**: print the planned changes without making them. Run dry first, review, then run for real.
- **Partial failure**: process every item, collect failures, report a summary, and exit non-zero if any failed — don't stop at the first error unless continuing is dangerous.
- **Locking**: if a scheduled job might overlap with itself, use a lock file (`flock` in cron) so two copies don't run at once.

```text
 Run log of a good automation script:
 2026-12-11 02:00:01 INFO  dns_audit starting: 3 domains, dry_run=True
 2026-12-11 02:00:02 INFO  example.com OK (A, AAAA, CAA present)
 2026-12-11 02:00:02 WARNING shop.example.com missing CAA record -> would add 0 issue "letsencrypt.org"
 2026-12-11 02:00:03 ERROR old.example.com lookup failed: NXDOMAIN
 2026-12-11 02:00:03 INFO  finished: 1 ok, 1 would change, 1 failed (exit 1)
```

## Commands to try

```bash
cd ~/py-lab && source .venv/bin/activate && pip install dnspython
cat > dns_audit.py <<'EOF'
"""Check that each domain has A and CAA records. Logs a summary and exits 1 on any problem."""
import argparse
import logging
import sys
from pathlib import Path

import dns.resolver

log = logging.getLogger("dns_audit")


def has_record(domain: str, rtype: str) -> bool:
    try:
        dns.resolver.resolve(domain, rtype, lifetime=5)
        return True
    except (dns.resolver.NoAnswer, dns.resolver.NXDOMAIN):
        return False


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("domains_file")
    p.add_argument("-v", "--verbose", action="store_true")
    args = p.parse_args()
    logging.basicConfig(level=logging.DEBUG if args.verbose else logging.INFO,
                        format="%(asctime)s %(levelname)s %(message)s")

    domains = [d.strip() for d in Path(args.domains_file).read_text().splitlines() if d.strip() and not d.startswith("#")]
    log.info("checking %d domains", len(domains))
    problems = 0
    for d in domains:
        try:
            missing = [t for t in ("A", "CAA") if not has_record(d, t)]
        except Exception:
            log.exception("%s: lookup failed", d)
            problems += 1
            continue
        if missing:
            log.warning("%s: missing %s", d, ", ".join(missing))
            problems += 1
        else:
            log.info("%s: OK", d)
    log.info("finished: %d ok, %d with problems", len(domains) - problems, problems)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
EOF
printf '%s\n' google.com github.com example.com > domains.txt
python3 dns_audit.py domains.txt; echo "exit=$?"
```

This is a good first public automation project: add tests, a README and a GitHub Actions workflow.

## Common mistakes

- Logging secrets (tokens in URLs or headers).
- Catching every exception and continuing silently, then exiting 0.
- Scripts that change things with no dry-run option.
- Cron jobs that overlap or fail with no alert because output goes nowhere.

## Self-check quiz

**Q1. Why prefer `log.info("host %s", host)` over `log.info(f"host {host}")`?**

> **Answer:** The %-style form defers formatting until the record is actually emitted, so disabled log levels cost almost nothing, and log aggregators can group messages by the template.

**Q2. What does `log.exception()` add compared to `log.error()`?**

> **Answer:** It logs at ERROR level and includes the full traceback of the exception being handled. It should be called inside an `except` block.

**Q3. A cron job always "succeeds" even when checks fail. What's wrong?**

> **Answer:** The script exits with code 0 regardless of failures. It should return a non-zero exit code when anything failed so cron wrappers, CI or monitoring can detect it.

**Q4. What does it mean for a script to be idempotent?**

> **Answer:** Running it multiple times leaves the system in the same state as running it once — it checks current state and only changes what's needed.

**Q5. Why add a `--dry-run` flag?**

> **Answer:** To preview exactly what the script would change without changing anything, so you can review before running it for real.

## Interview questions

**How do you make a Python automation script production-ready?**

> **Answer:** Configuration via arguments and environment variables instead of hard-coding; structured logging at the right levels without secrets; timeouts and limited retries on network calls; input validation; idempotent changes with a dry-run mode; clear exit codes; handling of partial failures with a summary; tests for the logic; and packaging with pinned dependencies, scheduled with locking and alerting on failure.

**What logging levels would you use, and what should never be logged?**

> **Answer:** DEBUG for internals, INFO for normal progress, WARNING for handled surprises, ERROR for failed operations, CRITICAL when the program can't continue. Never log passwords, tokens, API keys, session cookies or unnecessary personal data.

**A scheduled job sometimes runs twice at the same time and corrupts data. How do you fix it?**

> **Answer:** Prevent overlap with a lock — `flock -n /var/lock/job.lock cmd` in cron, a systemd timer (which won't start a second instance of the same service), or a distributed lock if it runs on several hosts — and make the job idempotent so a rerun is harmless.

**What is structured logging and why is it useful?**

> **Answer:** Writing logs as machine-readable records, typically one JSON object per line with consistent fields. Log platforms can then filter and aggregate by field (status, host, duration) instead of parsing free text, which makes dashboards, alerts and incident investigations much faster.
