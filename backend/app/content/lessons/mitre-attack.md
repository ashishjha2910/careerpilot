---
title: MITRE ATT&CK
summary: The shared language for attacker behaviour — tactics, techniques and procedures, how defenders use ATT&CK to plan detections and investigate incidents, with web-facing examples.
minutes: 45
match: MITRE ATT&CK | Adversary techniques
---

## Why it matters

When security teams describe an attack, they use MITRE ATT&CK: "initial access via T1190, then credential access via T1110". It's a free, public knowledge base of real attacker behaviour, and it turns vague worries into specific things you can detect and test. Security operations job descriptions and interviews mention it constantly.

## The structure

- **Tactics** — the attacker's *goal* at each stage (the "why"). The Enterprise matrix has 14, such as Initial Access, Execution, Persistence, Privilege Escalation, Credential Access, Lateral Movement and Exfiltration.
- **Techniques** — *how* they achieve the goal, with IDs like **T1190**. **Sub-techniques** add detail, like **T1110.004** (Credential Stuffing).
- **Procedures** — the specific way a particular group or malware performed a technique.
- Each technique page lists examples, **detections** (data sources to watch) and **mitigations**.

```text
 Recon → Resource Dev → Initial Access → Execution → Persistence → Privilege Esc → Defense Evasion
       → Credential Access → Discovery → Lateral Movement → Collection → C2 → Exfiltration → Impact
```

## Techniques a CDN/WAF/infrastructure defender sees most

| Technique | ID | Example in your world | Where you'd detect or stop it |
| --- | --- | --- | --- |
| Exploit Public-Facing Application | T1190 | SQL injection, Log4Shell, an unpatched CMS plugin | WAF events, origin app logs, patching |
| Active Scanning: Vulnerability Scanning | T1595.002 | Bots probing `/wp-admin`, `/.env`, `/.git/` | WAF/CDN logs, rate limits, bot management |
| Brute Force: Password Guessing / Credential Stuffing | T1110.001 / T1110.004 | Login floods using leaked passwords | Login logs, rate limiting, MFA |
| Valid Accounts | T1078 | Stolen employee credentials used on SSO or a VPN/ZTNA portal | Identity provider logs, impossible-travel alerts |
| External Remote Services | T1133 | Attacking exposed SSH, RDP or VPN gateways | Firewall and auth logs; Zero Trust instead of exposed services |
| Scheduled Task/Job: Cron | T1053.003 | Malicious cron job on a compromised server | Host monitoring (see Linux for defenders) |
| Account Manipulation: SSH Authorized Keys | T1098.004 | Attacker adds a key for persistence | File-integrity monitoring of authorized_keys |
| Resource Hijacking | T1496 | Cryptominer on a compromised server | CPU alerts, unusual outbound connections |
| Network Denial of Service | T1498 | Volumetric DDoS against your origin | CDN/DDoS protection, origin shielding |
| Endpoint Denial of Service | T1499 | Application-layer floods of expensive requests | Rate limits, caching, WAF |

## How defenders use ATT&CK

1. **Threat-informed planning**: pick the techniques most relevant to your environment and check whether you can *see* and *stop* each one. Map existing detections to technique IDs to find gaps (the ATT&CK Navigator colours a matrix by coverage).
2. **Investigations**: label each step of an incident with techniques, which makes reports clear and comparable.
3. **Testing**: use **Atomic Red Team** tests (small, safe simulations of techniques, in a lab) to prove a detection actually fires.
4. **Communication**: a shared vocabulary between SOC, engineering and management.

Related frameworks: the **Cyber Kill Chain** (Lockheed Martin, a simpler 7-stage model) and **MITRE D3FEND** (defensive techniques).

## Commands to try

```bash
# Browse techniques offline: MITRE publishes ATT&CK as STIX JSON on GitHub
curl -sL https://raw.githubusercontent.com/mitre/cti/master/enterprise-attack/enterprise-attack.json -o attack.json
python3 - <<'EOF'
import json
data = json.load(open("attack.json"))
for o in data["objects"]:
    if o.get("type") != "attack-pattern" or o.get("revoked") or o.get("x_mitre_deprecated"):
        continue
    ext = next((r["external_id"] for r in o.get("external_references", []) if r.get("source_name") == "mitre-attack"), "")
    if ext in {"T1190", "T1110", "T1078", "T1133", "T1498", "T1595"}:
        tactics = ", ".join(p["phase_name"] for p in o.get("kill_chain_phases", []))
        print(f"{ext:8} {o['name']:45} [{tactics}]")
EOF
```

Exercise: take one incident you've read about (for example a public post-mortem) and map each step to an ATT&CK technique.

## Common mistakes

- Treating ATT&CK as a checklist to "complete" — prioritise techniques relevant to your environment.
- Claiming coverage because a log exists, without a tested detection.
- Confusing tactics (goals) with techniques (methods).

## Self-check quiz

**Q1. What's the difference between a tactic and a technique?**

> **Answer:** A tactic is the attacker's goal at a stage (for example Credential Access); a technique is the method used to reach it (for example T1110 Brute Force).

**Q2. Which technique ID covers exploiting a vulnerability in a public website?**

> **Answer:** T1190, Exploit Public-Facing Application.

**Q3. An attacker logs into the ZTNA portal with an employee's stolen password. Which technique is that?**

> **Answer:** T1078, Valid Accounts (possibly preceded by phishing or credential stuffing).

**Q4. How can ATT&CK help find gaps in a SOC's detections?**

> **Answer:** By mapping existing detections to technique IDs, visualising coverage (for example in ATT&CK Navigator) and comparing it with the techniques most relevant to the organisation's threats.

**Q5. What is Atomic Red Team used for?**

> **Answer:** Running small, controlled simulations of ATT&CK techniques in a lab or test environment to verify that detections and alerts actually fire.

## Interview questions

**What is MITRE ATT&CK and how would you use it in a SOC?**

> **Answer:** A public knowledge base of adversary tactics and techniques based on real-world observations. In a SOC I'd use it to map detections and find coverage gaps, prioritise new detections for relevant techniques, label incidents consistently, and test detections with technique simulations.

**Map a web application compromise to ATT&CK.**

> **Answer:** Scanning for vulnerabilities (T1595.002), exploiting the public application (T1190), executing commands through a web shell (T1505.003 for the web shell as persistence, plus command interpreter T1059), harvesting credentials from config files (T1552.001), moving to other systems (lateral movement techniques), and exfiltrating data (for example T1041 over the C2 channel).

**How does a Zero Trust approach reduce the techniques available to attackers?**

> **Answer:** It removes directly exposed remote services (T1133), requires strong authentication and device checks for every access, which makes stolen passwords (T1078) less useful, and grants access per application instead of to the whole network, limiting lateral movement.

**What's the difference between ATT&CK and the Cyber Kill Chain?**

> **Answer:** The Kill Chain is a high-level, linear seven-stage model of an intrusion. ATT&CK is far more detailed, with many tactics and hundreds of techniques that attackers can use in any order, plus detections and mitigations for each — better for building and measuring defences.
