---
title: Portfolio projects and interview preparation
summary: Turning what you've learned into proof — portfolio projects that get interviews, telling your experience with STAR, and preparing for technical, troubleshooting and behavioural rounds.
minutes: 60
match: Portfolio projects | Interview preparation | Portfolio and interviews | Projects | Interviews
---

## Why it matters

Recruiters shortlist on evidence, and interviewers hire people who can explain what they did and why. This lesson turns your roadmap into three things: projects that prove skills, stories that explain your experience, and a preparation routine for each interview round.

## Portfolio projects that get interviews

A good portfolio project:

- solves a **real, recognisable problem** in your target field (DNS and TLS checks, a CDN cache analyser, an alerting script) rather than a tutorial clone;
- has a **README** with what it does, why, an architecture diagram, how to run it, screenshots and "what I'd improve next";
- shows **engineering practice**: tests, CI, Docker, sensible logging and error handling, no secrets in the repo;
- is **small enough to finish** — three finished projects beat ten half-done ones.

Project ideas mapped to target roles:

| Target role | Project |
| --- | --- |
| CDN / WAF engineer | Edge health checker: DNS chain, TLS expiry, cache headers and WAF presence for a list of domains, with a dashboard |
| Network security | Certificate and DNS hygiene scanner with a report of weak TLS, expiring certs and dangling CNAMEs (only on domains you own or are authorised to test) |
| Cloud / DevOps | A small app deployed to AWS with Terraform, GitHub Actions and CloudWatch alarms — then destroyed |
| Security operations | Log analyser that detects brute-force patterns in sample auth logs and produces alerts |
| Automation | A CLI tool with retries, pagination, logging, tests and a Docker image |

Never put employer code, data, hostnames or screenshots in a public portfolio. Rebuild ideas independently with public data.

## Telling your experience: STAR

Structure each story as **Situation, Task, Action, Result**, keeping most of the time on *Action* — what *you* did — and ending with a measurable result and what you learned.

```text
 S  "Our team had to move 200+ Zero Trust applications to connectors in another region."
 T  "I owned the connector changes and the verification for each application."
 A  "I attached replacement connectors, redeployed each app, and checked every mapping. When the API
     reported success but old connectors stayed attached, I tested a command-line fix on a staging
     app first, then rolled it out."
 R  "Every mapping passed verification, and I delivered a report my senior used to close the change.
     I learned to never trust an API's success response without independent verification."
```

Prepare 6–8 stories that cover: a technical problem you solved, a mistake you made and fixed, working under a deadline, learning something fast, a disagreement, improving a process, and a time you went beyond the task. Each story can answer several questions.

## The interview rounds

| Round | What they test | How to prepare |
| --- | --- | --- |
| Recruiter screen | Fit, communication, salary and notice period, location | 60-second introduction; know your numbers and availability |
| Technical fundamentals | Networking, Linux, DNS, HTTP/TLS, security basics, scripting | The self-check and interview sections of these lessons |
| Troubleshooting scenario | Method under ambiguity | Talk through layers out loud: scope → DNS → network → TLS → app → logs |
| Hands-on / take-home | Can you actually do it | Practise small scripts timed; read the task twice; write a README |
| Hiring manager / behavioural | Ownership, learning, teamwork | STAR stories; questions for them |

### Your 60-second introduction

> "I'm an Information Security Intern on the CDN and WAF team at Times Internet, where I work with Akamai CDN, WAF and Zero Trust access. My main work has been a 200-plus application connector migration and Python automation — DNS checks across thousands of certificate domains and making a large data job reliable and about 30 times faster. Before that I trained as a Java developer, which is why I automate rather than click. I'm looking for an infrastructure or network security role where I can grow into cloud — I'm currently learning AWS and Terraform."

### During technical questions

- Think aloud; interviewers grade your reasoning as much as the answer.
- If you don't know, say so, then reason from fundamentals: "I haven't used X, but I'd expect it works like Y because…"
- Ask clarifying questions in scenario questions (scope, recent changes, what's already been checked).

### Questions to ask them

- "What does a typical week look like for this role, and what would success look like in six months?"
- "How is on-call or incident work handled, and how are juniors supported?"
- "What's the biggest infrastructure or security challenge the team is working on now?"

## Commands to try

```bash
# A quick self-assessment: answer each out loud in under 2 minutes, then check the lesson
cat <<'EOF'
1. What happens when you type https://example.com into a browser?
2. A site is slow for users in one region only. How do you troubleshoot?
3. Explain DNS TTL and why a change may take time to appear.
4. What is the difference between a WAF and a network firewall?
5. Explain TLS and what a certificate proves.
6. Explain Zero Trust in two sentences.
7. How would you make a flaky Python script that calls an API reliable?
8. Tell me about a time you found a problem nobody had noticed.
EOF

# Check your public footprint the way a recruiter would
gh repo list --limit 10 --json name,description,stargazerCount
```

## Common mistakes

- Listing tools without being able to explain a single project that used them.
- Reciting definitions instead of describing what *you* did.
- Saying "we" for everything — interviewers need to know your part.
- Claiming skills you've only read about; it's discovered in one follow-up question.
- Not asking any questions at the end.

## Self-check quiz

**Q1. What does STAR stand for, and which part should take the most time?**

> **Answer:** Situation, Task, Action, Result. Action — what you personally did — should take most of the time.

**Q2. What makes a portfolio project convincing to an infrastructure hiring manager?**

> **Answer:** It solves a real problem in their field, has a clear README with architecture and run instructions, shows tests, CI, Docker and sensible error handling, and contains no secrets or employer data.

**Q3. You're asked about a technology you haven't used. What's a good response?**

> **Answer:** Say honestly that you haven't used it, then show how you'd approach it by relating it to concepts or tools you know, and mention how you'd learn it.

**Q4. Why prepare a 60-second introduction?**

> **Answer:** Nearly every interview starts with "tell me about yourself". A prepared, concise answer sets the agenda around your strongest experience and target role.

**Q5. What should you never include in a public portfolio from your job?**

> **Answer:** Employer code, internal data, hostnames, configurations, screenshots, customer names or security findings.

## Interview questions

**Tell me about yourself.**

> **Answer:** Use the 60-second introduction: current role and team, your two strongest pieces of work with results, your background, and the role you're looking for, connecting it to the job you're interviewing for.

**Why do you want to move into infrastructure/security rather than development?**

> **Answer:** Explain genuinely: you enjoy understanding how systems connect and fail, your internship showed you like work where reliability and security matter, and your development background helps you automate infrastructure tasks. Close with how this role fits that direction.

**Tell me about a mistake you made.**

> **Answer:** Choose a real, moderate mistake; explain what happened, how you noticed, how you fixed it and limited the impact, and the specific habit you changed afterwards (for example always testing on staging or verifying results independently).

**Where do you see yourself in two to three years?**

> **Answer:** Growing from a junior into a solid infrastructure or security engineer who owns systems end to end, with cloud and IaC skills (AWS, Terraform) added to your CDN, WAF and Zero Trust experience, and ideally a relevant certification.
