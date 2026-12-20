---
title: Linux for defenders
summary: Using Linux like a security analyst — reading auth and system logs, spotting suspicious logins, processes and persistence, hardening a server and collecting evidence safely.
minutes: 60
match: Linux for defenders
---

## Why it matters

Most servers on the internet run Linux, and attackers who get in leave traces: failed and successful logins, new users, unusual processes, scheduled jobs, unexpected network connections. A security operations engineer needs to find those traces quickly — and harden servers so they're harder to break into in the first place.

## Where the evidence lives

| Source | What it shows |
| --- | --- |
| `/var/log/auth.log` (Debian/Ubuntu) or `/var/log/secure` (RHEL) | SSH logins, failed passwords, sudo use, new users |
| `journalctl` | Everything systemd logs: services, kernel, SSH (`-u ssh` or `-u sshd`) |
| `last`, `lastb`, `lastlog` | Successful logins, failed logins, last login per user |
| `/etc/passwd`, `/etc/shadow`, `/etc/group`, `/etc/sudoers*` | Accounts, password hashes, groups, admin rights |
| `~/.ssh/authorized_keys` | Keys that can log in as each user (a favourite persistence spot) |
| `crontab -l`, `/etc/cron*`, `systemctl list-timers` | Scheduled tasks (persistence) |
| `/etc/systemd/system/` | Services, including any an attacker added |
| `ss -tunap`, `ps aux` | Live network connections and processes |
| `/tmp`, `/var/tmp`, `/dev/shm` | World-writable places where dropped tools often appear |

## Investigating logins

```bash
sudo grep "Failed password" /var/log/auth.log | awk '{print $(NF-3)}' | sort | uniq -c | sort -rn | head   # top attacking IPs
sudo grep "Accepted" /var/log/auth.log | tail -20          # successful logins: who, from where, password or key?
sudo grep -E "Invalid user|authentication failure" /var/log/auth.log | tail
last -aiw | head -20                                       # recent sessions with source IPs
sudo lastb | head                                          # failed logins (needs sudo)
sudo grep sudo /var/log/auth.log | grep COMMAND | tail     # what was run with sudo
```

Red flags: a successful login from an IP that just produced hundreds of failures (a brute force that worked), logins at odd hours or from unexpected countries, root logging in directly, a new key added to `authorized_keys`, and sudo use by an account that shouldn't have it.

## Hunting for persistence and odd processes

```bash
awk -F: '$3 == 0 {print $1}' /etc/passwd                    # accounts with UID 0 (should only be root)
awk -F: '$7 !~ /(nologin|false)$/ {print $1, $7}' /etc/passwd   # accounts that can log in
getent group sudo; getent group wheel                       # who has admin rights
sudo find / -name authorized_keys -exec ls -l {} \; 2>/dev/null
for u in $(cut -d: -f1 /etc/passwd); do sudo crontab -l -u "$u" 2>/dev/null | sed "s/^/$u: /"; done
ls -la /etc/cron.* /etc/systemd/system/ ; systemctl list-timers --all
ps -eo pid,user,etime,cmd --sort=-%cpu | head -15           # busiest processes (cryptominers show up here)
sudo ss -tunap | grep ESTAB                                 # established connections and owning process
sudo find /tmp /var/tmp /dev/shm -type f -mtime -2 -ls 2>/dev/null   # recently dropped files
sudo find / -xdev -perm -4000 -type f -mtime -7 2>/dev/null # recently changed setuid binaries
```

## Hardening a server (baseline)

1. **Patch**: `sudo apt update && sudo apt upgrade`; enable unattended security updates.
2. **SSH**: key-only auth, no root login, limit allowed users, restrict port 22 to known IPs or a VPN/bastion (see the SSH lesson).
3. **Firewall**: default deny inbound; allow only required ports (`ufw` or nftables, plus cloud security groups).
4. **Least privilege**: no shared accounts; specific sudo rules; services as dedicated users.
5. **Remove what you don't use**: unneeded packages, services and open ports (`ss -tlnp`).
6. **Logging**: keep auth logs, ship them off the server to a central system so an attacker can't erase them; consider `auditd` for detailed auditing.
7. **Brute-force protection**: fail2ban (bans IPs after repeated failures).
8. **Integrity and file permissions**: secrets at 600, check for world-writable files and unexpected setuid binaries.

Benchmarks such as the **CIS Benchmarks** list hundreds of checks; tools like **Lynis** (`sudo lynis audit system`) score a host against them.

## Collecting evidence safely

If a server may be compromised, preserve evidence before "fixing" anything — rebooting or deleting files destroys it. Follow your incident response process (see that lesson): isolate the host from the network if needed, record what you run, copy logs elsewhere, and prefer collecting data over changing the system.

```bash
mkdir -p ~/evidence && cd ~/evidence
date -u > collected_at.txt
sudo cp /var/log/auth.log* . 2>/dev/null; ps auxf > processes.txt; sudo ss -tunap > connections.txt
last -aiw > logins.txt; sudo find / -xdev -mtime -1 -type f 2>/dev/null > files_changed_24h.txt
sha256sum * > SHA256SUMS                     # prove the evidence wasn't altered later
```

## Commands to try

Run these on your own WSL or lab VM:

```bash
sudo apt install -y lynis fail2ban
sudo lynis audit system --quick | tail -30     # hardening index and top suggestions
journalctl -u ssh --since "24 hours ago" | tail  # or -u sshd on some distributions
awk -F: '$3 >= 1000 {print $1}' /etc/passwd     # human user accounts
sudo ss -tlnp                                    # what is listening — is all of it needed?
```

## Common mistakes

- Rebooting or "cleaning up" a compromised server before collecting evidence.
- Keeping logs only on the server an attacker controls.
- Leaving password SSH logins and root login enabled.
- Forgetting persistence locations beyond cron: systemd units, authorized_keys, shell startup files (`~/.bashrc`).

## Self-check quiz

**Q1. Where do you find SSH login attempts on Ubuntu?**

> **Answer:** `/var/log/auth.log`, or `journalctl -u ssh`.

**Q2. Many failed logins from one IP are followed by an "Accepted password" from the same IP. What does it suggest?**

> **Answer:** A successful brute-force attack: the attacker guessed a password. Treat the host as compromised and start incident response.

**Q3. Name three places attackers hide persistence on Linux.**

> **Answer:** Any three of: cron jobs, systemd services or timers, `~/.ssh/authorized_keys`, shell startup files such as `.bashrc`, new user accounts or extra UID-0 accounts, setuid binaries.

**Q4. Why ship logs to a central system?**

> **Answer:** So an attacker who gains root on the server can't erase the evidence, and so analysts can search and correlate across many servers.

**Q5. Why shouldn't you reboot a possibly compromised server straight away?**

> **Answer:** Rebooting destroys volatile evidence such as running processes, network connections and in-memory malware, and may trigger attacker clean-up. Collect evidence first, following the incident process.

## Interview questions

**How would you check whether a Linux server has been compromised?**

> **Answer:** Review auth logs for unexpected successful logins and brute-force patterns; check for new or UID-0 accounts, changes to sudoers and authorized_keys; review running processes and established connections for anything unusual; look at cron, systemd units and timers for persistence; find recently modified files in system and temp directories; and compare against known-good baselines or integrity tools. I'd preserve evidence before changing anything and escalate through the incident process.

**How do you harden a new Linux server?**

> **Answer:** Patch and enable automatic security updates; key-only SSH without root login and restricted source IPs; a default-deny firewall; least-privilege users and sudo; remove unneeded services and packages; run services as dedicated users; centralised logging and auditd; fail2ban; and check against a CIS benchmark with a tool like Lynis.

**What is fail2ban and what are its limits?**

> **Answer:** It watches logs for repeated failures and temporarily bans the offending IPs in the firewall. It reduces brute-force noise but doesn't stop distributed attacks from many IPs or a single correct guess, so key-only authentication and restricted SSH access matter more.

**What is the difference between /etc/passwd and /etc/shadow?**

> **Answer:** `/etc/passwd` is world-readable and lists accounts, UIDs, home directories and shells. `/etc/shadow` is readable only by root and holds the password hashes and password ageing information.
