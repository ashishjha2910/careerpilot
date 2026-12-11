---
title: Filesystem, users and permissions
summary: Finding your way around the Linux filesystem, managing users and groups, and reading and setting permissions safely.
minutes: 60
match: Filesystem, users and permissions | Linux fundamentals
---

## Why it matters

Servers, containers and cloud instances run Linux. A service that "won't start" is very often a file in the wrong place or a permission problem, and a leaked private key is often a file that was readable by everyone. You need to move around confidently and read `ls -l` output at a glance.

## The filesystem layout

Everything lives under one tree starting at `/` (there are no drive letters).

```text
 /
 ├── etc/        configuration files (nginx, ssh, systemd units in /etc/systemd/system)
 ├── var/        changing data: logs in /var/log, web roots, databases, caches
 ├── home/       users' home directories (/home/ashish = ~)
 ├── root/       the root user's home
 ├── usr/        installed programs and libraries (/usr/bin, /usr/lib)
 ├── opt/        optional / third-party software
 ├── tmp/        temporary files, often cleared on reboot
 ├── dev/        devices as files (/dev/null, disks)
 ├── proc/ sys/  virtual files exposing kernel and process information
 └── mnt/        mount points (in WSL, /mnt/c is your Windows C: drive)
```

Paths: **absolute** paths start with `/` (`/etc/nginx/nginx.conf`); **relative** paths start from where you are (`../logs`). `~` is your home, `.` is the current directory, `..` the parent.

## Essential navigation and file commands

```bash
pwd                      # where am I?
ls -la                   # list everything, including hidden dot-files, with details
cd /var/log && ls -lt    # go somewhere and list newest first
cat file.txt             # print a file
less /var/log/syslog     # page through a long file (q to quit, / to search)
head -n 20 file; tail -n 50 file; tail -f app.log    # first/last lines, follow live
cp a b; mv a b; rm file; mkdir -p dir/sub; rm -r dir  # copy, move/rename, delete, make dirs
find /etc -name "*.conf" -mtime -1      # .conf files changed in the last day
grep -rn "listen 443" /etc/nginx/       # search inside files, with line numbers
du -sh /var/log/*; df -h                # what uses space; free disk per filesystem
```

`rm` has no recycle bin. Read the command twice before pressing Enter, especially with `-r` and wildcards.

## Users and groups

Every process runs as a **user**, and every user belongs to one or more **groups**. **root** (UID 0) can do anything. Services usually run as dedicated low-privilege users (`www-data`, `nginx`, `postgres`) so a compromised service cannot take over the machine.

```bash
whoami; id                         # your user, UID, and groups
sudo adduser deploy                # create a user (Debian/Ubuntu)
sudo usermod -aG docker deploy     # add to a group (-a = append; without it you REPLACE all groups)
getent passwd deploy               # user record (from /etc/passwd)
getent group docker                # group members
sudo -u postgres psql              # run one command as another user
```

`sudo` runs a command as root and logs it; prefer it to logging in as root. Group changes apply to new login sessions.

## Reading permissions

```text
 $ ls -l /etc/ssh/sshd_config ~/.ssh/id_ed25519 /usr/bin/passwd
 -rw-r--r-- 1 root   root   3254 Nov 2 10:11 /etc/ssh/sshd_config
 -rw------- 1 ashish ashish  411 Dec 1 09:40 /home/ashish/.ssh/id_ed25519
 -rwsr-xr-x 1 root   root  59976 Feb 6  2024 /usr/bin/passwd

  - rw- r-- r--
  |  |   |   |
  |  |   |   +-- others: read
  |  |   +------ group:  read
  |  +---------- owner:  read + write
  +------------- type: - file, d directory, l symlink
```

| Letter | On a file | On a directory |
| --- | --- | --- |
| r (4) | read contents | list names inside |
| w (2) | modify contents | create, delete, rename files inside |
| x (1) | execute as a program | enter it (`cd`) and reach files inside |

**Octal notation** adds the numbers per group: `rwx = 7`, `rw- = 6`, `r-x = 5`, `r-- = 4`.

- `644` → `rw-r--r--` — normal files, config files
- `600` → `rw-------` — private keys, `.env` files, secrets
- `755` → `rwxr-xr-x` — directories and scripts others may run
- `700` → `rwx------` — private directories such as `~/.ssh`
- **Never** use `777` to "fix" a problem: it lets any user or compromised process change the file.

```bash
chmod 600 ~/.ssh/id_ed25519        # set exact permissions
chmod u+x deploy.sh                 # add execute for the owner
sudo chown www-data:www-data /var/www/site -R   # change owner and group, recursively
umask                               # default permission mask for new files (often 0022)
```

### Special bits

- **setuid** (`s` in the owner's x position, as on `/usr/bin/passwd`): the program runs with the file owner's privileges. Unexpected setuid binaries are a classic privilege-escalation finding.
- **sticky bit** on a directory (`t`, as on `/tmp`): users can delete only their own files.

## Commands to try

```bash
# Explore and inspect
ls -la ~ /etc | head -30
stat /etc/passwd                     # full metadata, including octal permissions
namei -l /var/log/syslog             # permissions of every directory on the path

# Practise permissions safely in a scratch directory
mkdir -p ~/perm-lab && cd ~/perm-lab
echo 'echo hello' > hi.sh
./hi.sh                              # Permission denied: no execute bit
chmod u+x hi.sh && ./hi.sh           # works
echo "SECRET=1" > .env && chmod 600 .env && ls -l .env

# Find risky files (read-only checks)
find ~ -type f -perm -o+w 2>/dev/null            # world-writable files in your home
find / -perm -4000 -type f 2>/dev/null | head    # setuid binaries on the system
```

## Common mistakes

- `usermod -G docker user` without `-a`, which removes the user from every other group.
- `chmod -R 777` to make an app work. Find the right owner and use `chown` plus `644`/`755` instead.
- Private keys with permissions wider than `600`: SSH refuses to use them ("UNPROTECTED PRIVATE KEY FILE").
- Editing files under `/mnt/c` from WSL and expecting Linux permissions to behave normally — Windows drives emulate them.

## Self-check quiz

**Q1. What does `chmod 640 app.conf` give the owner, group and others?**

> **Answer:** Owner read + write (6), group read (4), others nothing (0): `rw-r-----`.

**Q2. A user can read a file's permissions as `rw-r--r--` but still gets "Permission denied" opening it. What else should you check?**

> **Answer:** The directories on the path: each one needs execute (`x`) permission for that user to reach the file. `namei -l /path/to/file` shows them all.

**Q3. Why do web servers run as `www-data` instead of root?**

> **Answer:** Least privilege: if the web server is compromised, the attacker only gets the rights of that low-privilege user, not full control of the machine.

**Q4. What permission should a private SSH key have?**

> **Answer:** 600 (`rw-------`), readable and writable only by its owner; `~/.ssh` itself should be 700.

**Q5. Where would you look for nginx's configuration and its logs?**

> **Answer:** Configuration under `/etc/nginx/` (nginx.conf, sites-enabled or conf.d), logs under `/var/log/nginx/` (access.log and error.log).

## Interview questions

**Explain Linux file permissions.**

> **Answer:** Each file has an owner, a group and permission bits for owner, group and others: read, write and execute. On directories, read lists names, write allows creating or deleting entries, and execute allows entering. Permissions are often written in octal, for example 644 for config files, 600 for secrets and 755 for executables and directories. Special bits include setuid, setgid and the sticky bit.

**An application can't write to its log file after a deployment. How do you troubleshoot?**

> **Answer:** Find which user the process runs as (`ps -o user= -p <pid>` or the systemd unit), then check the file and every parent directory with `ls -l` or `namei -l`. Usually the file is owned by root after a deploy script ran with sudo. Fix ownership with `chown` to the service user and appropriate modes, rather than widening permissions. Also check the disk is not full (`df -h`) and, on some systems, SELinux or AppArmor denials.

**What is the difference between `sudo` and `su`?**

> **Answer:** `sudo` runs a single command with elevated privileges using your own password, and is controlled and logged through sudoers rules. `su` switches to another user's shell, usually needing that user's password (root's for `su -`). `sudo` is preferred because it gives granular, auditable access without sharing the root password.

**What is the principle of least privilege, with a Linux example?**

> **Answer:** Give each user or process only the access it needs. For example, run nginx as `www-data`, make its config readable but not writable by that user, keep secrets at 600 owned by the service user, and grant admins specific sudo commands instead of the root password.
