"""Starting templates for career goals. These are generic entry-level expectations for editing,
not authoritative job requirements. Certification names are suggestions only: no prices or
requirements are claimed here (cost and exam details are recorded per certification in Step 5).

Levels use the profile scale: learning < practical_exposure < verified.
"""

from __future__ import annotations

V, P, L = "verified", "practical_exposure", "learning"


def _goal(key, title, description, required, optional, certs, roadmap=None, min_years=0):
    return {
        "key": key, "title": title, "description": description, "min_experience_years": min_years,
        "required": [{"skill": s, "level": lvl, "category": c} for s, lvl, c in required],
        "optional": [{"skill": s, "level": lvl, "category": c} for s, lvl, c in optional],
        "certifications": certs, "roadmap_template": roadmap,
    }


GOAL_TEMPLATES: list[dict] = [
    _goal("cloud_engineer", "Cloud Engineer",
          "Designs, deploys and operates workloads on a public cloud with infrastructure as code.",
          [("Linux", V, "Operating systems"), ("Networking", V, "Networking"), ("AWS", P, "Cloud"), ("Python", P, "Language"),
           ("Terraform", P, "IaC"), ("Docker", P, "Containers"), ("Git", V, "Tooling")],
          [("Kubernetes", L, "Containers"), ("CI/CD", P, "DevOps"), ("Bash", P, "Language")],
          ["AWS Certified Cloud Practitioner", "AWS Certified Solutions Architect – Associate", "HashiCorp Certified: Terraform Associate"],
          roadmap="cloud_infrastructure"),
    _goal("infrastructure_engineer", "Infrastructure Engineer",
          "Keeps servers, networks and core services reliable, observable and secure.",
          [("Linux", V, "Operating systems"), ("Networking", V, "Networking"), ("DNS", V, "Networking"), ("Bash", P, "Language"),
           ("Python", P, "Language"), ("Prometheus", P, "Monitoring")],
          [("AWS", P, "Cloud"), ("Terraform", P, "IaC"), ("Grafana", P, "Monitoring")],
          ["CompTIA Linux+", "CompTIA Network+"], roadmap="cloud_infrastructure"),
    _goal("devops_engineer", "DevOps Engineer",
          "Automates build, test and deployment pipelines and the infrastructure they run on.",
          [("Linux", V, "Operating systems"), ("Git", V, "Tooling"), ("Docker", P, "Containers"), ("CI/CD", P, "DevOps"),
           ("Terraform", P, "IaC"), ("Python", P, "Language"), ("AWS", P, "Cloud")],
          [("Kubernetes", P, "Containers"), ("Prometheus", P, "Monitoring"), ("Grafana", L, "Monitoring")],
          ["Certified Kubernetes Administrator (CKA)", "HashiCorp Certified: Terraform Associate"], roadmap="cloud_infrastructure"),
    _goal("network_engineer", "Network Engineer",
          "Designs and troubleshoots routed and switched networks, DNS and load balancing.",
          [("Networking", V, "Networking"), ("DNS", V, "Networking"), ("TCP/IP", V, "Networking"), ("Firewalls", P, "Security"),
           ("Load Balancing", P, "Networking"), ("Linux", P, "Operating systems")],
          [("Python", P, "Language"), ("AWS", L, "Cloud")],
          ["Cisco CCNA", "CompTIA Network+"], roadmap="cloud_infrastructure"),
    _goal("cdn_waf_engineer", "CDN / WAF Engineer",
          "Operates edge delivery and web application security: caching, origins, TLS and WAF policy.",
          [("CDN", V, "Edge"), ("HTTP", V, "Networking"), ("DNS", V, "Networking"), ("TLS", P, "Security"), ("WAF", P, "Security"),
           ("OWASP Top 10", P, "Security"), ("Python", P, "Language")],
          [("Akamai", P, "Edge"), ("AWS", L, "Cloud"), ("Linux", P, "Operating systems")],
          ["Vendor CDN/WAF certifications (e.g. Akamai)"], roadmap="cloud_infrastructure"),
    _goal("security_operations_engineer", "Security Operations Engineer",
          "Monitors, detects and responds to security events across infrastructure and applications.",
          [("Networking", V, "Networking"), ("Linux", P, "Operating systems"), ("Threat Detection", P, "Security"),
           ("Incident Response", P, "Security"), ("OWASP Top 10", P, "Security"), ("Python", P, "Language")],
          [("WAF", P, "Security"), ("AWS", L, "Cloud"), ("SIEM", L, "Security")],
          ["CompTIA Security+", "CompTIA CySA+"], roadmap="security_operations"),
    _goal("backend_engineer", "Backend Engineer",
          "Builds and maintains APIs, data models and services.",
          [("Python", V, "Language"), ("FastAPI", P, "Framework"), ("SQL", V, "Data"), ("REST APIs", V, "Architecture"),
           ("Git", V, "Tooling"), ("Docker", P, "Containers")],
          [("Java", P, "Language"), ("Spring Boot", P, "Framework"), ("AWS", L, "Cloud")],
          ["Oracle Certified Professional: Java SE Developer"], roadmap="backend_python"),
]

GOAL_TEMPLATES_BY_KEY = {g["key"]: g for g in GOAL_TEMPLATES}
