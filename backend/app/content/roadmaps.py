"""Predefined roadmap templates. Creating a roadmap from one produces a *draft* the user reviews,
edits and then activates (docs/DEVELOPMENT_STATUS.md D6).

Structure: phase -> module -> task. Tasks are (title, task_type, estimated_minutes, [resource keys]).
`requires` lists module keys this module builds on; the first task of the module then depends on
the last task of each required module. Resource keys must exist in app.content.resources.CATALOG.
Estimates are rough starting points for a beginner; adjust them to your own pace.
"""

from __future__ import annotations


def M(key, title, skill, topic, tasks, requires=()):
    return {"key": key, "title": title, "skill": skill, "topic": topic, "requires": list(requires), "tasks": tasks}


def checkpoint(title, minutes=90):
    return M(f"cp-{title.lower().replace(' ', '-')}", "Checkpoint", None, None, [(title, "milestone", minutes, [])])


CLOUD_INFRA = {
    "key": "cloud_infrastructure",
    "title": "Cloud / Infrastructure Engineer",
    "description": "Networking → Linux → Python automation → CDN & security → AWS → DevOps → job readiness.",
    "hours_per_week": 10,
    "phases": [
        {"title": "Networking fundamentals", "description": "How packets, names and encrypted connections actually work.", "modules": [
            M("net-models", "TCP/IP and the OSI model", "TCP/IP", "TCP/IP", [
                ("Map each OSI layer to a real protocol you use daily", "learn", 60, []),
                ("Capture a TCP handshake with tcpdump or Wireshark and annotate it", "practice", 90, []),
            ]),
            M("net-dns", "DNS", "DNS", "DNS", [
                ("Read: what DNS is and how resolution works", "read", 30, ["cf-dns"]),
                ("Trace a lookup with dig +trace; explain each hop", "practice", 60, []),
                ("Compare A, AAAA, CNAME, MX, TXT and NS records with real examples", "exercise", 45, []),
            ]),
            M("net-http", "HTTP/HTTPS and TLS", "HTTP", "HTTP/HTTPS", [
                ("Read MDN's HTTP overview: methods, status codes, headers", "read", 90, ["mdn-http"]),
                ("Read how TLS handshakes and certificates work", "read", 30, ["cf-tls"]),
                ("Inspect a site's certificate chain with openssl s_client", "practice", 45, []),
            ], requires=["net-models"]),
            M("net-subnets", "Subnetting, routing and firewalls", "Networking", "Subnetting", [
                ("Read how subnetting works", "read", 30, ["cf-subnet"]),
                ("Solve 20 CIDR/subnet calculation exercises without a calculator", "exercise", 90, []),
                ("Explain routing tables and default gateways using `ip route`", "learn", 45, []),
                ("Write stateful firewall rules (iptables or nftables) for a web server", "practice", 90, []),
            ], requires=["net-models"]),
            M("net-lb", "Load balancing", "Load Balancing", "Load balancing", [
                ("Read how load balancers distribute traffic", "read", 20, ["cf-load-balancing"]),
                ("Compare L4 vs L7 balancing and health checks", "learn", 45, []),
            ], requires=["net-http"]),
            checkpoint("Networking checkpoint: explain an HTTPS request end to end"),
        ]},
        {"title": "Linux administration", "description": "Be productive and safe on a Linux server.", "modules": [
            M("lx-basics", "Filesystem, users and permissions", "Linux", "Linux fundamentals", [
                ("Work through the first part of The Linux Command Line", "read", 300, ["tlcl"]),
                ("Create users and groups; practise chmod/chown on a test directory", "practice", 60, []),
            ]),
            M("lx-processes", "Processes, systemd and logs", "Linux", "systemd", [
                ("Manage processes with ps, top, kill and signals", "practice", 60, []),
                ("Write a systemd service unit for a small script", "practice", 90, ["systemd-service"]),
                ("Investigate a failing service with journalctl", "exercise", 60, []),
            ], requires=["lx-basics"]),
            M("lx-bash", "SSH and Bash scripting", "Bash", "Bash scripting", [
                ("Set up key-based SSH and harden sshd_config", "practice", 60, []),
                ("Write a Bash script with arguments, exit codes and error handling", "exercise", 120, ["bash-manual"]),
            ], requires=["lx-basics"]),
            M("lx-net", "Networking commands and troubleshooting", "Linux", "Troubleshooting", [
                ("Use ss, ip, ping, traceroute, curl and dig to diagnose a broken connection", "exercise", 90, []),
            ], requires=["lx-basics", "net-subnets"]),
            checkpoint("Linux checkpoint: troubleshoot a service that will not start"),
        ]},
        {"title": "Python automation", "description": "Automate infrastructure work with Python.", "modules": [
            M("py-basics", "Python fundamentals", "Python", "Python fundamentals", [
                ("Work through the official Python tutorial", "read", 600, ["python-tutorial"]),
                ("Solve 10 small scripting exercises (files, dicts, comprehensions)", "exercise", 180, []),
            ]),
            M("py-apis", "REST APIs, JSON, auth and pagination", "Python", "REST APIs", [
                ("Read the Requests quickstart", "read", 60, ["requests-docs"]),
                ("Call a public JSON API, handle pagination and rate limits", "practice", 120, []),
                ("Handle errors with retries and timeouts", "exercise", 60, []),
            ], requires=["py-basics"]),
            M("py-logging", "Logging and robust scripts", "Python", "Logging", [
                ("Read the Logging HOWTO", "read", 60, ["python-logging"]),
                ("Build a DNS audit script: resolve a list of domains, log results to CSV", "project", 240, []),
            ], requires=["py-apis", "net-dns"]),
            checkpoint("Python checkpoint: publish the DNS audit script on GitHub"),
        ]},
        {"title": "CDN and web security", "description": "Edge delivery, caching and web application security.", "modules": [
            M("cdn-arch", "CDN architecture and caching", "CDN", "CDN architecture", [
                ("Read what a CDN is and how edge caching works", "read", 20, ["cf-cdn"]),
                ("Read MDN on HTTP caching and Cache-Control", "read", 60, ["mdn-http-caching"]),
                ("Measure cache hit/miss headers on three real sites", "practice", 60, []),
                ("Explain origin servers, shielding and origin failover", "learn", 45, []),
            ], requires=["net-http"]),
            M("cdn-waf", "WAF and OWASP Top 10", "WAF", "WAF", [
                ("Read what a WAF is", "read", 20, ["cf-waf"]),
                ("Study the OWASP Top 10 and write one example per category", "read", 120, ["owasp-top10"]),
                ("Review the OWASP cheat sheets for XSS and SQL injection", "read", 60, ["owasp-cheatsheets"]),
            ], requires=["net-http"]),
            M("cdn-akamai", "Akamai fundamentals", "Akamai", "Akamai fundamentals", [
                ("Explore Akamai TechDocs: property configuration concepts", "read", 120, ["akamai-techdocs"]),
                ("Explain DNS-based routing (CNAME to edge hostname)", "learn", 45, []),
            ], requires=["cdn-arch"]),
            checkpoint("CDN checkpoint: diagram a request through CDN, WAF and origin"),
        ]},
        {"title": "AWS cloud", "description": "Core AWS services for infrastructure roles. Use the free tier carefully.", "modules": [
            M("aws-core", "EC2, IAM and S3", "AWS", "AWS core", [
                ("Read: what is EC2", "read", 45, ["aws-ec2"]),
                ("Read: what is IAM; create a least-privilege user", "practice", 90, ["aws-iam"]),
                ("Read: what is S3; host a static file with correct permissions", "practice", 90, ["aws-s3"]),
                ("Set a billing alarm before launching anything", "practice", 20, []),
            ], requires=["lx-basics"]),
            M("aws-net", "VPC, Route 53 and load balancers", "AWS", "VPC", [
                ("Read: what is Amazon VPC", "read", 60, ["aws-vpc"]),
                ("Build a VPC with public and private subnets", "practice", 120, []),
                ("Read: what is Route 53; route a test domain", "read", 45, ["aws-route53"]),
            ], requires=["aws-core", "net-subnets"]),
            M("aws-edge", "CloudFront, ACM and CloudWatch", "AWS", "CloudFront", [
                ("Read: what is CloudFront", "read", 45, ["aws-cloudfront"]),
                ("Read: what is CloudWatch; create a dashboard and an alarm", "practice", 90, ["aws-cloudwatch"]),
            ], requires=["aws-net", "cdn-arch"]),
            checkpoint("AWS checkpoint: deploy a web app behind a load balancer, then tear it down"),
        ]},
        {"title": "DevOps", "description": "Version control, containers, infrastructure as code, CI/CD and monitoring.", "modules": [
            M("dv-git", "Git", "Git", "Git", [
                ("Read Pro Git chapters 1–3", "read", 240, ["pro-git"]),
                ("Practise branching, rebasing and resolving a merge conflict", "practice", 60, []),
            ]),
            M("dv-docker", "Docker", "Docker", "Containers", [
                ("Work through Docker's getting started guide", "read", 240, ["docker-get-started"]),
                ("Containerise a FastAPI app with a multi-stage Dockerfile", "project", 180, ["docker-compose"]),
            ], requires=["lx-basics"]),
            M("dv-terraform", "Terraform", "Terraform", "Infrastructure as Code", [
                ("Follow HashiCorp's getting-started Terraform tutorials", "read", 240, ["terraform-tutorials"]),
                ("Rebuild your AWS VPC in Terraform with remote state", "project", 300, []),
            ], requires=["aws-net"]),
            M("dv-ci", "CI/CD with GitHub Actions", "CI/CD", "GitHub Actions", [
                ("Read the GitHub Actions quickstart", "read", 60, ["github-actions"]),
                ("Add lint, test and image build to a repository's pipeline", "project", 180, []),
            ], requires=["dv-git", "dv-docker"]),
            M("dv-monitoring", "Prometheus and Grafana", "Prometheus", "Monitoring", [
                ("Read the Prometheus overview", "read", 60, ["prometheus-overview"]),
                ("Scrape a service and build a Grafana dashboard with an alert", "project", 240, ["grafana-docs"]),
            ], requires=["dv-docker"]),
            checkpoint("DevOps checkpoint: push-to-deploy pipeline with monitoring"),
        ]},
        {"title": "Job readiness", "description": "Turn the work into evidence and practise explaining it.", "modules": [
            M("jr-portfolio", "Portfolio projects", None, "Projects", [
                ("Write READMEs with architecture diagrams for your three best projects", "project", 240, []),
                ("Record what each project proves, then update your profile skills honestly", "assessment", 60, []),
            ]),
            M("jr-interview", "Interview preparation", None, "Interviews", [
                ("Answer 30 networking and Linux interview questions out loud", "assessment", 180, []),
                ("Do two mock interviews (troubleshooting + behavioural)", "assessment", 120, []),
                ("Tailor your resume to three target job descriptions", "practice", 120, []),
            ], requires=["jr-portfolio"]),
            checkpoint("Ready to apply: profile, resume and projects reviewed", 60),
        ]},
    ],
}

BACKEND_PYTHON = {
    "key": "backend_python",
    "title": "Backend Engineer (Python)",
    "description": "Python → HTTP & REST → SQL → FastAPI → testing & Docker → job readiness.",
    "hours_per_week": 10,
    "phases": [
        {"title": "Python and HTTP", "description": "Language fluency and the web's request model.", "modules": [
            M("bp-python", "Python fundamentals", "Python", "Python fundamentals", [
                ("Work through the official Python tutorial", "read", 600, ["python-tutorial"]),
                ("Solve 15 exercises using classes, generators and typing", "exercise", 240, []),
            ]),
            M("bp-http", "HTTP and REST design", "REST APIs", "REST APIs", [
                ("Read MDN's HTTP overview", "read", 90, ["mdn-http"]),
                ("Design a REST resource model for a small app (endpoints, status codes)", "exercise", 90, []),
            ]),
        ]},
        {"title": "Data", "description": "Relational modelling and SQL.", "modules": [
            M("bp-sql", "SQL and PostgreSQL", "SQL", "SQL", [
                ("Work through the PostgreSQL tutorial", "read", 240, ["postgres-tutorial"]),
                ("Write 25 queries: joins, aggregates, window functions", "exercise", 240, []),
                ("Design a normalised schema with constraints for a job tracker", "project", 120, []),
            ]),
        ]},
        {"title": "Building APIs", "description": "A production-shaped API with FastAPI.", "modules": [
            M("bp-fastapi", "FastAPI", "FastAPI", "REST APIs", [
                ("Follow the FastAPI tutorial through dependencies and security", "read", 600, ["fastapi-tutorial"]),
                ("Build a CRUD API with validation, pagination and auth", "project", 480, []),
            ], requires=["bp-python", "bp-http", "bp-sql"]),
            M("bp-logging", "Logging and errors", "Python", "Logging", [
                ("Read the Logging HOWTO; add structured logs and error handling", "practice", 120, ["python-logging"]),
            ], requires=["bp-fastapi"]),
            checkpoint("API checkpoint: deployed API with docs and tests"),
        ]},
        {"title": "Shipping", "description": "Containers, CI and version control.", "modules": [
            M("bp-git", "Git", "Git", "Git", [("Read Pro Git chapters 1–3", "read", 240, ["pro-git"])]),
            M("bp-docker", "Docker", "Docker", "Containers", [
                ("Work through Docker's getting started guide", "read", 240, ["docker-get-started"]),
                ("Run the API and PostgreSQL with Docker Compose", "project", 120, ["docker-compose"]),
            ], requires=["bp-fastapi"]),
            M("bp-ci", "CI with GitHub Actions", "CI/CD", "GitHub Actions", [
                ("Add tests and linting to a GitHub Actions workflow", "project", 120, ["github-actions"]),
            ], requires=["bp-git", "bp-docker"]),
        ]},
        {"title": "Job readiness", "description": "Evidence and interview practice.", "modules": [
            M("bp-jr", "Portfolio and interviews", None, "Interviews", [
                ("Write a README with architecture and trade-offs for your API", "project", 120, []),
                ("Practise 30 backend interview questions (HTTP, SQL, Python)", "assessment", 180, []),
                ("Do a mock system-design interview", "assessment", 90, []),
            ]),
            checkpoint("Ready to apply", 60),
        ]},
    ],
}

SECURITY_OPS = {
    "key": "security_operations",
    "title": "Security Operations Engineer",
    "description": "Networking → Linux → web security → detection & response → automation → job readiness.",
    "hours_per_week": 8,
    "phases": [
        {"title": "Foundations", "description": "What normal traffic and systems look like.", "modules": [
            M("so-net", "Networking and DNS", "Networking", "Networking", [
                ("Read how DNS resolution works", "read", 30, ["cf-dns"]),
                ("Read how TLS works", "read", 30, ["cf-tls"]),
                ("Capture and annotate normal web traffic with Wireshark", "practice", 120, []),
            ]),
            M("so-linux", "Linux for defenders", "Linux", "Linux fundamentals", [
                ("Work through the first part of The Linux Command Line", "read", 300, ["tlcl"]),
                ("Find failed SSH logins and sudo usage in system logs", "exercise", 60, []),
            ]),
        ]},
        {"title": "Web application security", "description": "Attacks defenders see most often.", "modules": [
            M("so-owasp", "OWASP Top 10", "OWASP Top 10", "OWASP Top 10", [
                ("Study the OWASP Top 10", "read", 120, ["owasp-top10"]),
                ("Read the OWASP cheat sheets for the top five risks", "read", 120, ["owasp-cheatsheets"]),
            ], requires=["so-net"]),
            M("so-waf", "WAF operations", "WAF", "WAF", [
                ("Read what a WAF is", "read", 20, ["cf-waf"]),
                ("Classify 20 sample WAF log entries as true or false positives", "exercise", 90, []),
            ], requires=["so-owasp"]),
        ]},
        {"title": "Detection and response", "description": "From alert to resolved incident.", "modules": [
            M("so-attack", "MITRE ATT&CK", "Threat Detection", "Adversary techniques", [
                ("Map five common attacks to ATT&CK techniques", "read", 120, ["mitre-attack"]),
                ("Write detection ideas for three of those techniques", "exercise", 90, []),
            ], requires=["so-linux"]),
            M("so-ir", "Incident response", "Incident Response", "Incident response", [
                ("Write an incident response runbook for a compromised web server", "project", 180, []),
            ], requires=["so-attack"]),
            checkpoint("Detection checkpoint: run a tabletop exercise with your runbook"),
        ]},
        {"title": "Automation", "description": "Automate triage with Python.", "modules": [
            M("so-py", "Python for security automation", "Python", "Automation", [
                ("Work through the official Python tutorial", "read", 600, ["python-tutorial"]),
                ("Write a script that enriches IPs from a log file and flags anomalies", "project", 240, ["requests-docs"]),
            ]),
        ]},
        {"title": "Job readiness", "description": "Evidence and interview practice.", "modules": [
            M("so-jr", "Portfolio and interviews", None, "Interviews", [
                ("Publish the runbook and automation script with write-ups", "project", 120, []),
                ("Practise 30 security operations interview questions", "assessment", 180, []),
            ]),
            checkpoint("Ready to apply", 60),
        ]},
    ],
}

ROADMAP_TEMPLATES: list[dict] = [CLOUD_INFRA, BACKEND_PYTHON, SECURITY_OPS]
ROADMAP_TEMPLATES_BY_KEY = {t["key"]: t for t in ROADMAP_TEMPLATES}


def template_summary(t: dict) -> dict:
    tasks = [task for ph in t["phases"] for m in ph["modules"] for task in m["tasks"]]
    return {
        "key": t["key"], "title": t["title"], "description": t["description"], "hours_per_week": t["hours_per_week"],
        "phases": [ph["title"] for ph in t["phases"]], "task_count": len(tasks),
        "estimated_hours": round(sum(task[2] for task in tasks) / 60),
    }
