"""Curated learning resources.

Rules (see docs/DEVELOPMENT_STATUS.md D8/D9):
- Every URL below was opened and confirmed to be a working page on VERIFIED_ON. None were made up.
- `cost="free"` is used only where the content was readable without signup or payment when checked
  (public documentation, or freely licensed books). Anything else is "unknown" with a note.
- Links can rot. The app re-checks them on request (POST /resources/{id}/check-link).
"""

from __future__ import annotations

VERIFIED_ON = "2026-11-29"
_DOCS = "Public documentation, free to read (checked 2026-11-29)."
_AWS = "Docs free to read (checked 2026-11-29). Hands-on steps in an AWS account can incur charges."


def _r(key, title, url, provider, skill, topic, rtype="documentation", difficulty="beginner", cost="free", note=_DOCS, minutes=None):
    return {
        "key": key, "title": title, "url": url, "provider": provider, "skill": skill, "topic": topic,
        "resource_type": rtype, "difficulty": difficulty, "cost": cost, "cost_notes": note, "estimated_minutes": minutes,
    }


CATALOG: list[dict] = [
    # Networking & web fundamentals
    _r("mdn-http", "HTTP: Hypertext Transfer Protocol", "https://developer.mozilla.org/en-US/docs/Web/HTTP", "MDN Web Docs", "HTTP", "HTTP/HTTPS"),
    _r("mdn-http-caching", "HTTP caching", "https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Caching", "MDN Web Docs", "HTTP", "Cache control", difficulty="intermediate"),
    _r("cf-dns", "What is DNS?", "https://www.cloudflare.com/learning/dns/what-is-dns/", "Cloudflare Learning Center", "DNS", "DNS", rtype="article", minutes=20),
    _r("cf-tls", "What is TLS (Transport Layer Security)?", "https://www.cloudflare.com/learning/ssl/transport-layer-security-tls/", "Cloudflare Learning Center", "TLS", "TLS/SSL", rtype="article", minutes=20),
    _r("cf-subnet", "What is a subnet? How subnetting works", "https://www.cloudflare.com/learning/network-layer/what-is-a-subnet/", "Cloudflare Learning Center", "Networking", "Subnetting", rtype="article", minutes=20),
    _r("cf-load-balancing", "What is load balancing?", "https://www.cloudflare.com/learning/performance/what-is-load-balancing/", "Cloudflare Learning Center", "Load Balancing", "Load balancing", rtype="article", minutes=15),
    _r("cf-cdn", "What is a CDN?", "https://www.cloudflare.com/learning/cdn/what-is-a-cdn/", "Cloudflare Learning Center", "CDN", "CDN architecture", rtype="article", minutes=15),
    _r("cf-waf", "What is a WAF (web application firewall)?", "https://www.cloudflare.com/learning/ddos/glossary/web-application-firewall-waf/", "Cloudflare Learning Center", "WAF", "WAF", rtype="article", minutes=15),
    # Linux
    _r("tlcl", "The Linux Command Line (free book)", "https://linuxcommand.org/tlcl.php", "William Shotts / LinuxCommand.org", "Linux", "Linux fundamentals", rtype="book",
       note="Free PDF under a Creative Commons licence (checked 2026-11-29).", minutes=1200),
    _r("bash-manual", "GNU Bash Reference Manual", "https://www.gnu.org/software/bash/manual/bash.html", "GNU Project", "Bash", "Bash scripting", difficulty="intermediate"),
    _r("systemd-service", "systemd.service: service unit configuration", "https://www.freedesktop.org/software/systemd/man/latest/systemd.service.html", "freedesktop.org", "Linux", "systemd", difficulty="intermediate"),
    # Python & backend
    _r("python-tutorial", "The Python Tutorial", "https://docs.python.org/3/tutorial/", "Python Software Foundation", "Python", "Python fundamentals", minutes=600),
    _r("python-logging", "Logging HOWTO", "https://docs.python.org/3/howto/logging.html", "Python Software Foundation", "Python", "Logging", difficulty="intermediate", minutes=60),
    _r("requests-docs", "Requests: HTTP for Humans", "https://requests.readthedocs.io/en/latest/", "Requests project", "Python", "REST APIs", minutes=90),
    _r("fastapi-tutorial", "FastAPI Tutorial – User Guide", "https://fastapi.tiangolo.com/tutorial/", "FastAPI", "FastAPI", "REST APIs", difficulty="intermediate", minutes=600),
    _r("postgres-tutorial", "PostgreSQL Tutorial", "https://www.postgresql.org/docs/current/tutorial.html", "PostgreSQL Global Development Group", "SQL", "SQL", minutes=240),
    _r("spring-boot-docs", "Spring Boot documentation", "https://docs.spring.io/spring-boot/index.html", "Spring / Broadcom", "Spring Boot", "Spring Boot", difficulty="intermediate"),
    # Security
    _r("owasp-top10", "OWASP Top 10", "https://owasp.org/www-project-top-ten/", "OWASP Foundation", "OWASP Top 10", "OWASP Top 10", minutes=120),
    _r("owasp-cheatsheets", "OWASP Cheat Sheet Series", "https://cheatsheetseries.owasp.org/", "OWASP Foundation", "Web Security", "Secure development", difficulty="intermediate"),
    _r("mitre-attack", "MITRE ATT&CK", "https://attack.mitre.org/", "MITRE", "Threat Detection", "Adversary techniques", difficulty="intermediate"),
    _r("akamai-techdocs", "Akamai TechDocs", "https://techdocs.akamai.com/", "Akamai", "Akamai", "Akamai fundamentals", difficulty="intermediate"),
    # AWS
    _r("aws-ec2", "What is Amazon EC2?", "https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/concepts.html", "Amazon Web Services", "AWS", "EC2", note=_AWS),
    _r("aws-vpc", "What is Amazon VPC?", "https://docs.aws.amazon.com/vpc/latest/userguide/what-is-amazon-vpc.html", "Amazon Web Services", "AWS", "VPC", note=_AWS),
    _r("aws-iam", "What is IAM?", "https://docs.aws.amazon.com/IAM/latest/UserGuide/introduction.html", "Amazon Web Services", "AWS", "IAM", note=_AWS),
    _r("aws-s3", "What is Amazon S3?", "https://docs.aws.amazon.com/AmazonS3/latest/userguide/Welcome.html", "Amazon Web Services", "AWS", "S3", note=_AWS),
    _r("aws-route53", "What is Amazon Route 53?", "https://docs.aws.amazon.com/Route53/latest/DeveloperGuide/Welcome.html", "Amazon Web Services", "AWS", "Route 53", note=_AWS),
    _r("aws-cloudfront", "What is Amazon CloudFront?", "https://docs.aws.amazon.com/AmazonCloudFront/latest/DeveloperGuide/Introduction.html", "Amazon Web Services", "AWS", "CloudFront", note=_AWS),
    _r("aws-cloudwatch", "What is Amazon CloudWatch?", "https://docs.aws.amazon.com/AmazonCloudWatch/latest/monitoring/WhatIsCloudWatch.html", "Amazon Web Services", "AWS", "CloudWatch", note=_AWS),
    _r("ms-learn", "Microsoft Learn training", "https://learn.microsoft.com/en-us/training/", "Microsoft", "Cloud Computing", "Cloud fundamentals", rtype="course",
       cost="unknown", note="Catalogue page loaded on 2026-11-29; pricing of individual items was not checked."),
    # DevOps
    _r("pro-git", "Pro Git (free book)", "https://git-scm.com/book/en/v2", "git-scm.com", "Git", "Git", rtype="book",
       note="Free to read online and download, CC BY-NC-SA 3.0 (checked 2026-11-29).", minutes=900),
    _r("docker-get-started", "Docker: Get started", "https://docs.docker.com/get-started/", "Docker", "Docker", "Containers", minutes=240),
    _r("docker-compose", "Docker Compose", "https://docs.docker.com/compose/", "Docker", "Docker", "Docker Compose", difficulty="intermediate"),
    _r("terraform-tutorials", "Terraform tutorials", "https://developer.hashicorp.com/terraform/tutorials", "HashiCorp", "Terraform", "Infrastructure as Code"),
    _r("github-actions", "GitHub Actions documentation", "https://docs.github.com/en/actions", "GitHub", "CI/CD", "GitHub Actions", difficulty="intermediate"),
    _r("prometheus-overview", "Prometheus overview", "https://prometheus.io/docs/introduction/overview/", "Prometheus", "Prometheus", "Monitoring", difficulty="intermediate", minutes=60),
    _r("grafana-docs", "Grafana documentation", "https://grafana.com/docs/grafana/latest/", "Grafana Labs", "Grafana", "Dashboards", difficulty="intermediate"),
    _r("kubernetes-docs", "Kubernetes documentation", "https://kubernetes.io/docs/home/", "Kubernetes / CNCF", "Kubernetes", "Container orchestration", difficulty="advanced"),
]

CATALOG_BY_KEY = {r["key"]: r for r in CATALOG}
assert len(CATALOG_BY_KEY) == len(CATALOG), "duplicate catalogue key"
