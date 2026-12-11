---
title: Processes, systemd and logs
summary: What processes are, how to find and stop them, how systemd runs services, and how to read logs with journalctl.
minutes: 60
match: Processes, systemd and logs | systemd
---

## Why it matters

"Is the service running? Why did it stop? What did it log?" are the first three questions of most incidents. On modern Linux (Ubuntu, Debian, RHEL, Amazon Linux) services are managed by **systemd**, and their logs go to the **journal**.

## Processes

A **process** is a running program. Each has a **PID**, a parent (PPID), an owner (user), and resource usage. PID 1 is the init system — systemd on most servers.

```bash
ps aux | head                 # all processes: user, PID, %CPU, %MEM, command
ps -ef --forest | less        # parent/child tree
pgrep -a nginx                # find PIDs by name
top                           # live view (press P = sort by CPU, M = by memory, q = quit)
htop                          # friendlier, if installed
```

### Signals

You stop processes by sending **signals**:

| Signal | Number | Meaning |
| --- | --- | --- |
| SIGTERM | 15 | "Please exit" — the program can clean up. Default for `kill`. |
| SIGKILL | 9 | Kernel kills it immediately; no cleanup. Last resort. |
| SIGHUP | 1 | Historically "terminal closed"; many daemons reload config on it. |
| SIGINT | 2 | What Ctrl+C sends. |

```bash
kill 1234          # SIGTERM
kill -9 1234       # SIGKILL, only if SIGTERM did not work
pkill -f "python app.py"
```

### Load, memory and the OOM killer

- `uptime` shows **load average** over 1, 5 and 15 minutes: roughly the number of processes running or waiting. Compare it with the CPU count (`nproc`).
- `free -h` shows memory. "available" matters more than "free", because Linux uses spare RAM as disk cache.
- When memory runs out, the kernel's **OOM killer** kills a process. Check with `journalctl -k | grep -i -E 'killed process|out of memory'`.

## systemd basics

systemd starts services at boot, restarts them if they crash, and tracks their state. Each service is described by a **unit file**.

```bash
systemctl status nginx              # running? since when? last log lines
sudo systemctl start|stop|restart nginx
sudo systemctl reload nginx         # re-read config without dropping connections (if supported)
sudo systemctl enable --now nginx   # start now AND at every boot
systemctl is-enabled nginx; systemctl is-active nginx
systemctl list-units --type=service --state=failed
systemctl cat nginx                 # show the unit file(s) in use
```

### Reading `systemctl status`

```text
 ● myapp.service - My API
      Loaded: loaded (/etc/systemd/system/myapp.service; enabled; preset: enabled)
      Active: failed (Result: exit-code) since Thu 2026-12-10 09:14:02 UTC; 3min ago
     Process: 4211 ExecStart=/opt/myapp/venv/bin/uvicorn app:app --port 8000 (code=exited, status=1/FAILURE)
    Main PID: 4211 (code=exited, status=1/FAILURE)

 Dec 10 09:14:02 web1 uvicorn[4211]: ERROR: [Errno 98] Address already in use
```

`enabled` = starts at boot. `failed` + `status=1` = the program exited with an error. The last log line is usually the real cause — here, another process already uses port 8000 (`ss -tlnp | grep 8000` would show it).

### Writing a unit file

```ini
# /etc/systemd/system/myapp.service
[Unit]
Description=My API
After=network-online.target
Wants=network-online.target

[Service]
User=myapp
Group=myapp
WorkingDirectory=/opt/myapp
EnvironmentFile=/etc/myapp/env
ExecStart=/opt/myapp/venv/bin/uvicorn app:app --host 127.0.0.1 --port 8000
Restart=on-failure
RestartSec=5
NoNewPrivileges=true

[Install]
WantedBy=multi-user.target
```

After creating or editing a unit: `sudo systemctl daemon-reload`, then `sudo systemctl enable --now myapp`. To change a packaged unit without editing it, use `sudo systemctl edit nginx`, which creates an override file.

**Timers** are systemd's alternative to cron: a `.timer` unit triggers a `.service` on a schedule (`systemctl list-timers`). Cron (`crontab -e`) still works and is common.

## Logs

### The journal

```bash
journalctl -u nginx                       # logs for one service
journalctl -u nginx -f                    # follow live (like tail -f)
journalctl -u myapp --since "30 min ago"  # time window
journalctl -u myapp -p err -b             # errors and worse, since last boot
journalctl -k                             # kernel messages (hardware, OOM killer)
journalctl --disk-usage
```

Priorities, most to least severe: emerg, alert, crit, **err**, **warning**, notice, info, debug.

### Classic log files

Many programs still write text files under `/var/log`:

- `/var/log/syslog` (Debian/Ubuntu) or `/var/log/messages` (RHEL) — general system log
- `/var/log/auth.log` or `/var/log/secure` — logins, sudo, SSH
- `/var/log/nginx/access.log` and `error.log`

**logrotate** compresses and deletes old logs on a schedule so they don't fill the disk.

```bash
sudo tail -f /var/log/nginx/error.log
sudo grep -c " 502 " /var/log/nginx/access.log                 # how many 502s
sudo awk '{print $9}' /var/log/nginx/access.log | sort | uniq -c | sort -rn   # count by status code
```

## Commands to try

WSL note: systemd is available in recent WSL versions when `/etc/wsl.conf` contains `[boot]` and `systemd=true` (then run `wsl --shutdown` from Windows and reopen). Check with `ps -p 1 -o comm=` — it should print `systemd`.

```bash
# Explore
systemctl list-units --type=service --state=running | head -20
systemctl list-units --state=failed
journalctl -b -p warning | tail -30
uptime; nproc; free -h

# Make your own service from a tiny script
sudo tee /usr/local/bin/heartbeat.sh >/dev/null <<'EOF'
#!/usr/bin/env bash
while true; do echo "heartbeat $(date -Is)"; sleep 10; done
EOF
sudo chmod 755 /usr/local/bin/heartbeat.sh
sudo tee /etc/systemd/system/heartbeat.service >/dev/null <<'EOF'
[Unit]
Description=Heartbeat demo
[Service]
ExecStart=/usr/local/bin/heartbeat.sh
Restart=on-failure
DynamicUser=yes
[Install]
WantedBy=multi-user.target
EOF
sudo systemctl daemon-reload && sudo systemctl start heartbeat
journalctl -u heartbeat -f          # Ctrl+C to stop following
sudo systemctl kill -s SIGKILL heartbeat; sleep 6; systemctl status heartbeat --no-pager   # Restart=on-failure brought it back

# Clean up
sudo systemctl stop heartbeat && sudo rm /etc/systemd/system/heartbeat.service /usr/local/bin/heartbeat.sh && sudo systemctl daemon-reload
```

## Common mistakes

- Editing a unit file and forgetting `systemctl daemon-reload`.
- Using `kill -9` first, which skips graceful shutdown and can corrupt data.
- `start` without `enable`, so the service is gone after the next reboot.
- Looking only at the application's own log file when the real error (permission denied, port in use, missing file) is in `journalctl -u <service>`.

## Self-check quiz

**Q1. What is the difference between `systemctl enable` and `systemctl start`?**

> **Answer:** `start` runs the service now. `enable` makes it start automatically at boot. `enable --now` does both.

**Q2. You changed `/etc/systemd/system/myapp.service` but nothing is different after a restart. What did you forget?**

> **Answer:** `sudo systemctl daemon-reload`, so systemd re-reads unit files.

**Q3. Which signal does `kill <pid>` send by default, and why try it before `kill -9`?**

> **Answer:** SIGTERM (15). The program can catch it and shut down cleanly (finish requests, flush data, remove lock files). SIGKILL cannot be caught, so it should be a last resort.

**Q4. How do you see only error-level logs from the current boot for the `myapp` service?**

> **Answer:** `journalctl -u myapp -p err -b`.

**Q5. A server's load average is 8.0 on a 2-CPU machine. What does that suggest?**

> **Answer:** Far more work is waiting than the CPUs can run (about 4× capacity), or many processes are stuck waiting on disk or network I/O. Investigate with `top`/`htop` and I/O tools before deciding.

## Interview questions

**A service won't start after a server reboot. Walk me through your troubleshooting.**

> **Answer:** `systemctl status <service>` to see its state, exit code and last log lines; then `journalctl -u <service> -b` for the full log. Common causes: it is not enabled, a dependency or mount wasn't ready, the config is invalid (test with the program's own check, such as `nginx -t`), the port is in use (`ss -tlnp`), a file or permission problem, or an environment variable missing. I fix the cause, `daemon-reload` if I edited the unit, restart, and confirm it is enabled.

**How do you find which process is using the most memory, and what happens when a server runs out of memory?**

> **Answer:** `top` or `htop` sorted by memory, or `ps aux --sort=-%mem | head`. When memory and swap are exhausted, the kernel's OOM killer picks a process (usually the largest) and kills it; the kernel log shows "Out of memory: Killed process ...". I'd confirm with `journalctl -k`, then fix the leak, add memory or set limits (for example `MemoryMax=` in the unit).

**What does `Restart=on-failure` do in a systemd unit?**

> **Answer:** If the service exits with a non-zero code, is killed by a signal or times out, systemd restarts it after `RestartSec`. It does not restart after a clean exit or `systemctl stop`. Combined with start-limit settings, it prevents endless restart loops.

**Where do you look for SSH login attempts on a Linux server?**

> **Answer:** `/var/log/auth.log` on Debian/Ubuntu or `/var/log/secure` on RHEL-based systems, or `journalctl -u ssh` (or `sshd`). Failed attempts show as "Failed password" or "Invalid user" lines.
