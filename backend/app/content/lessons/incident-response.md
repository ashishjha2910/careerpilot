---
title: Incident response
summary: Handling security and operational incidents — the incident lifecycle, severity, roles, first-hour actions, evidence, communication, runbooks and blameless post-incident reviews.
minutes: 60
match: Incident response
---

## Why it matters

Incidents are when an organisation finds out how good its engineers really are. A calm, methodical responder who contains damage, preserves evidence and communicates clearly is valuable at any level. Junior engineers are usually involved in the first steps — triage, data gathering, running runbooks — so knowing the process makes you useful immediately.

## The lifecycle

Two common frameworks describe the same flow: **NIST SP 800-61** (Preparation; Detection & Analysis; Containment, Eradication & Recovery; Post-Incident Activity) and the **SANS** six steps (Preparation, Identification, Containment, Eradication, Recovery, Lessons Learned).

```text
 Preparation ──> Detection & analysis ──> Containment ──> Eradication ──> Recovery ──> Lessons learned
  runbooks,        alert → triage →        stop the        remove the      restore,      blameless review,
  logging,         confirm, scope,         spread / bleed  cause (malware, monitor       action items that
  contacts,        severity                (isolate, block, accounts, vuln) closely      feed Preparation
  access                                   disable)
```

## Triage and severity

First decide: is it real, how bad, and who needs to know?

| Severity | Example | Response |
| --- | --- | --- |
| SEV1 / Critical | Confirmed breach of customer data; main site down; active ransomware | All hands now, incident commander, leadership and possibly legal informed |
| SEV2 / High | Compromised server contained to one system; major feature down | Dedicated responders immediately |
| SEV3 / Medium | Single account compromise; degraded performance | Same-day handling |
| SEV4 / Low | Blocked scan; policy violation without impact | Ticket, normal hours |

Severity drives who is paged, how often updates go out and whether external notification may be required.

## Roles

- **Incident commander (IC)**: coordinates, decides, keeps people focused. Doesn't do the hands-on fixing.
- **Operations/technical lead(s)**: investigate and act.
- **Communications lead**: status updates to stakeholders (and customers if needed).
- **Scribe**: keeps a timestamped timeline of findings and actions.

Small teams combine roles, but someone must coordinate and someone must write things down.

## The first hour: practical checklist

1. **Declare** the incident in the agreed channel; start a timeline (UTC times).
2. **Scope**: what's affected, since when, how many users/systems? What changed recently (deploys, config, certificates)?
3. **Preserve evidence** before changing things: export logs, record running processes and connections, snapshot disks/VMs where possible.
4. **Contain** proportionately: block attacking IPs at the WAF, disable a compromised account, revoke tokens/keys, isolate a host from the network, roll back a bad deploy.
5. **Communicate**: regular updates with what's known, what's being done, next update time — even "no change".
6. **Escalate** early when unsure. Being wrong about severity is cheap; being late is expensive.

Containment trade-offs matter: shutting a server down stops the attacker but destroys memory evidence; blocking too broadly at a WAF can block customers.

## Communication template

```text
 [SEV2] Elevated 5xx errors on shop.example.com — update 3 (10:45 UTC)
 Impact:   ~8% of checkout requests failing since 09:58 UTC; other pages normal.
 Cause:    Origin TLS certificate expired at 09:57 UTC; the CDN can't connect to origin.
 Actions:  New certificate issued and being deployed (ETA 11:00). CDN error page enabled.
 Next update: 11:05 UTC or sooner.   IC: <name>   Channel: #inc-2026-1211
```

## Eradication and recovery

Remove the root cause, not just the symptom: patch the vulnerability, remove persistence (accounts, keys, cron jobs, web shells), rotate every credential that might be exposed, rebuild compromised hosts from known-good images rather than "cleaning" them. Restore service gradually and **monitor closely** for recurrence.

## Post-incident review (blameless)

Within days, write up: summary, impact, timeline, root cause and contributing factors (the "5 whys"), what went well, what didn't, and **action items with owners and dates**. Blameless means focusing on how the system and process allowed the failure, not on punishing a person — people only report honestly when it's safe to.

## Runbooks

A runbook is a step-by-step guide for a known situation ("WAF blocking legitimate traffic", "certificate expiring", "suspicious login on a server"): how to confirm it, the commands to run, how to contain it, whom to call. Runbooks let a junior engineer act correctly at 3 a.m.

## Commands to try

Write a mini runbook and a first-response evidence script for a Linux host (lab use):

```bash
mkdir -p ~/ir-lab && cd ~/ir-lab
cat > collect.sh <<'EOF'
#!/usr/bin/env bash
# First-response evidence collection: read-only, run with sudo
set -euo pipefail
out="evidence_$(hostname)_$(date -u +%Y%m%dT%H%M%SZ)"; mkdir -p "$out"
date -u                          > "$out/collected_at_utc.txt"
uptime                           > "$out/uptime.txt"
ps auxf                          > "$out/processes.txt"
ss -tunap                        > "$out/connections.txt"
last -aiw                        > "$out/logins.txt"
cp /var/log/auth.log* "$out/" 2>/dev/null || journalctl -u ssh --since "-48h" > "$out/ssh_journal.txt"
for u in $(cut -d: -f1 /etc/passwd); do crontab -l -u "$u" 2>/dev/null | sed "s/^/$u: /"; done > "$out/crontabs.txt"
find /tmp /var/tmp /dev/shm -type f -mtime -2 -ls 2>/dev/null > "$out/recent_tmp_files.txt"
(cd "$out" && sha256sum * > SHA256SUMS)
tar czf "$out.tgz" "$out" && echo "Saved $out.tgz — copy it off this host"
EOF
chmod +x collect.sh && sudo ./collect.sh
```

## Common mistakes

- Fixing first and documenting never — the timeline is lost.
- Rebooting or wiping a compromised host before collecting evidence.
- Rotating only the obviously leaked credential, leaving others the attacker could have read.
- Silence: stakeholders hearing nothing for an hour assume the worst.
- Post-mortems that blame individuals, so problems are hidden next time.

## Self-check quiz

**Q1. Name the four phases of the NIST incident response lifecycle.**

> **Answer:** Preparation; Detection and Analysis; Containment, Eradication and Recovery; Post-Incident Activity.

**Q2. Why preserve evidence before containment actions like rebooting?**

> **Answer:** Rebooting or changing the system destroys volatile data (processes, connections, memory) and can overwrite logs that show how the attacker got in and what they accessed.

**Q3. What does the incident commander do?**

> **Answer:** Coordinates the response: assigns roles, sets priorities, makes decisions and keeps communication flowing, rather than doing the hands-on fixing.

**Q4. What makes a post-incident review "blameless"?**

> **Answer:** It looks for system and process causes and improvements instead of blaming individuals, so people share information honestly and the same failure is prevented.

**Q5. An attacker had shell access to a server for a day. What must you rotate?**

> **Answer:** Every credential that host could access: SSH keys, API tokens and keys in config or environment files, database passwords, cloud role credentials, and any secrets readable by the compromised accounts — then rebuild the host from a known-good image.

## Interview questions

**Walk me through how you'd respond to an alert about a possible compromised server.**

> **Answer:** Validate the alert against logs to confirm it's real, then declare an incident and start a timeline. Scope it: which host, which accounts, since when, and what else it can reach. Preserve evidence (logs, processes, connections, disk snapshot) and contain it by isolating the host and disabling affected accounts or keys. Escalate according to severity, investigate the entry point and persistence, eradicate by rebuilding and rotating credentials, recover with close monitoring, and finish with a blameless review and action items.

**How do you communicate during an incident?**

> **Answer:** Regular, structured updates on a predictable schedule in an agreed channel: impact, current understanding, actions in progress and the next update time, written for the audience (technical detail for responders, impact and ETA for stakeholders). Facts only, no speculation presented as fact, and a clear incident commander as point of contact.

**Tell me about an incident you've been involved in.**

> **Answer:** Use STAR with a real operational issue — for example a migration where verification found failed mappings: what you noticed, how you investigated the cause (such as an access error during a change), how you fixed and re-verified it, how you communicated with your senior, and what you'd do differently. Never share confidential details.

**What's the difference between containment and eradication?**

> **Answer:** Containment stops the incident from spreading or causing more damage (isolating a host, blocking an IP, disabling an account). Eradication removes the root cause and the attacker's foothold (patching the vulnerability, removing malware and persistence, rotating credentials) so it can't come back.
