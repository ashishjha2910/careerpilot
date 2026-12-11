---
title: SSH and Bash scripting
summary: Logging in securely with SSH keys, copying files and tunnelling, then writing safe, useful Bash scripts for operations work.
minutes: 75
match: SSH and Bash scripting | Bash scripting
---

## Why it matters

SSH is how you reach servers; Bash is how you automate the repetitive parts once you are there. Small, careful scripts — check a list of hosts, rotate a log, verify a deployment — are one of the quickest ways to show value as a junior infrastructure engineer.

## SSH

SSH (Secure Shell) gives you an encrypted terminal on a remote machine, on TCP port 22 by default.

### Key-based authentication

Use a key pair instead of passwords. The **private key** stays on your machine; the **public key** goes into `~/.ssh/authorized_keys` on the server.

```text
 Your laptop                                          Server
 ~/.ssh/id_ed25519      (private, chmod 600)          ~/.ssh/authorized_keys
 ~/.ssh/id_ed25519.pub  (public)  ----- copied ---->  contains your public key

 Login: the server sends a challenge; your client signs it with the private key;
        the server checks the signature with the public key. The private key never leaves your laptop.
```

```bash
ssh-keygen -t ed25519 -C "ashish@laptop"     # create a key pair (set a passphrase)
ssh-copy-id deploy@203.0.113.20              # install the public key on a server
ssh deploy@203.0.113.20                      # log in
ssh -i ~/.ssh/work_key deploy@host           # use a specific key
ssh -v deploy@host                           # verbose: shows why a login fails
```

The first time you connect, SSH shows the server's **host key fingerprint** and stores it in `~/.ssh/known_hosts`. If it later changes, SSH warns loudly — that can mean the server was rebuilt, or that someone is intercepting the connection. Verify before accepting.

### ~/.ssh/config saves typing

```text
Host web1
    HostName 203.0.113.20
    User deploy
    IdentityFile ~/.ssh/id_ed25519

Host private-db
    HostName 10.0.2.15
    User admin
    ProxyJump web1            # reach a private host through a bastion
```

Now `ssh web1` and `ssh private-db` just work.

### Copying files and tunnels

```bash
scp app.tar.gz web1:/tmp/                     # copy a file to the server
rsync -avz --delete ./site/ web1:/var/www/site/   # sync a directory efficiently
ssh -L 5433:localhost:5432 web1               # local port 5433 -> the server's PostgreSQL on 5432
```

### Hardening the SSH server

In `/etc/ssh/sshd_config` (then `sudo sshd -t` to validate and `sudo systemctl reload ssh`):

```text
PasswordAuthentication no
PermitRootLogin no
PubkeyAuthentication yes
```

Also restrict port 22 in the firewall or security group to known IPs or a bastion/VPN, and consider fail2ban. Keep a second session open while changing SSH settings so you can't lock yourself out.

## Bash scripting

### A safe script template

```bash
#!/usr/bin/env bash
# check-sites.sh - report HTTP status and response time for each URL in a file
set -euo pipefail            # stop on errors, unset variables and failed pipes

usage() { echo "Usage: $0 <urls-file>" >&2; exit 2; }
[[ $# -eq 1 ]] || usage
file="$1"
[[ -r "$file" ]] || { echo "Cannot read $file" >&2; exit 1; }

failures=0
while IFS= read -r url; do
  [[ -z "$url" || "$url" == \#* ]] && continue            # skip blank lines and comments
  if out=$(curl -s -o /dev/null -w '%{http_code} %{time_total}' --max-time 10 "$url"); then
    read -r code secs <<< "$out"
  else
    code="000"; secs="-"
  fi
  printf '%-40s %s %ss\n' "$url" "$code" "$secs"
  [[ "$code" =~ ^(2|3) ]] || failures=$((failures + 1))
done < "$file"

echo "Failures: $failures"
[[ $failures -eq 0 ]]          # exit code 0 only if everything succeeded
```

### The pieces

- **Shebang** `#!/usr/bin/env bash` picks the interpreter. Make the script executable with `chmod +x`.
- **`set -euo pipefail`**: `-e` exits on a failing command, `-u` errors on unset variables, `-o pipefail` makes a pipeline fail if any part fails.
- **Variables**: `name="value"` (no spaces around `=`), use as `"$name"`. **Always double-quote** variables, or spaces in values split them into several arguments.
- **Arguments**: `$1`, `$2` …, `$#` count, `"$@"` all arguments safely quoted, `$0` script name.
- **Exit codes**: 0 = success, anything else = failure. `$?` holds the last command's code.
- **Tests**: `[[ -f file ]]` file exists, `-d` directory, `-z "$s"` empty, `"$a" == "$b"`, `$n -gt 5`.
- **Command substitution**: `today=$(date +%F)`.
- **Loops**: `for host in web1 web2; do ...; done` and `while read -r line; do ...; done < file`.
- **Functions**: `log() { echo "$(date -Is) $*"; }`.
- **Redirection**: `>` overwrite, `>>` append, `2>` errors, `2>&1` errors to the same place as output, `| tee file` show and save.

### Text-processing toolkit

```bash
grep -E "ERROR|WARN" app.log                    # filter lines
cut -d' ' -f1 access.log | sort | uniq -c | sort -rn | head    # top client IPs
awk '$9 >= 500 {print $7}' access.log | sort | uniq -c | sort -rn | head   # paths returning 5xx
sed -n '100,120p' big.log                       # print lines 100-120
sed -i.bak 's/old.example.com/new.example.com/g' site.conf   # in-place replace, keeping a backup
xargs -n1 -P4 ./check.sh < hosts.txt            # run in parallel, 4 at a time
```

## Commands to try

```bash
# 1. SSH config and keys (safe to run)
ls -la ~/.ssh 2>/dev/null
ssh-keygen -lf ~/.ssh/id_ed25519.pub 2>/dev/null || echo "no ed25519 key yet: ssh-keygen -t ed25519"

# 2. Build and run the site checker above
mkdir -p ~/bash-lab && cd ~/bash-lab
printf '%s\n' "https://example.com" "https://github.com" "# a comment" "https://httpbin.org/status/503" > urls.txt
nano check-sites.sh        # paste the script, save
chmod +x check-sites.sh
./check-sites.sh urls.txt; echo "exit code: $?"

# 3. Lint your scripts (catches quoting bugs)
sudo apt install -y shellcheck && shellcheck check-sites.sh
```

## Common mistakes

- Unquoted variables: `rm -rf $dir/` with an empty `$dir` becomes `rm -rf /`. Quote, use `set -u`, and validate inputs.
- Parsing `ls` output in scripts instead of using globs (`for f in *.log`) or `find -print0 | xargs -0`.
- Password logins and root login left enabled on internet-facing servers.
- Committing private keys or `.env` files to Git.

## Self-check quiz

**Q1. Which SSH key file goes onto the server, and which must never leave your laptop?**

> **Answer:** The public key (`id_ed25519.pub`) goes into the server's `~/.ssh/authorized_keys`. The private key (`id_ed25519`) stays on your laptop with permissions 600.

**Q2. What does `set -euo pipefail` do?**

> **Answer:** `-e` exits when a command fails, `-u` treats unset variables as errors, and `-o pipefail` makes a pipeline return failure if any command in it fails, not only the last.

**Q3. Why write `"$file"` instead of `$file`?**

> **Answer:** Without quotes, a value containing spaces or wildcards is split into several words or expanded, so the command gets the wrong arguments. Quoting keeps it as one argument.

**Q4. How would you reach a database on a private subnet from your laptop through a bastion host?**

> **Answer:** Use SSH local port forwarding through the bastion: `ssh -L 5433:db.internal:5432 user@bastion`, then connect your client to `localhost:5433`. The bastion forwards the traffic to the database's private address.

**Q5. SSH warns "REMOTE HOST IDENTIFICATION HAS CHANGED". What should you do?**

> **Answer:** Don't just accept it. Confirm through another channel whether the server was rebuilt or its key rotated; only then remove the old entry with `ssh-keygen -R host`. Otherwise it may be a man-in-the-middle attack.

## Interview questions

**How does SSH key authentication work, and why is it better than passwords?**

> **Answer:** The server stores your public key. When you connect, it sends a challenge that your client signs with the private key; the server verifies the signature with the public key. The private key is never transmitted, can be protected with a passphrase and an agent, and is not guessable like a password, so brute-force attacks don't work. Keys can also be revoked per person.

**How would you harden SSH on a new server?**

> **Answer:** Use key-only authentication (`PasswordAuthentication no`), disable root login, allow only specific users or groups, restrict port 22 to a VPN, bastion or known IPs in the firewall, keep the OS patched, monitor auth logs and optionally add fail2ban or MFA. Validate the config with `sshd -t` and keep a session open while reloading.

**Write a quick command to find the top 10 IP addresses in an nginx access log.**

> **Answer:** `awk '{print $1}' /var/log/nginx/access.log | sort | uniq -c | sort -rn | head -10` — print the first field, sort so duplicates are adjacent, count them, sort by count descending and show the top ten.

**What is the difference between `>` and `>>`, and what does `2>&1` do?**

> **Answer:** `>` overwrites the file with the command's output; `>>` appends. `2>&1` redirects standard error to wherever standard output is going, so both end up in the same file or pipe.
