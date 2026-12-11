"""Deterministic job-description analysis (pure; no AI required).

Extracts, from the text alone:
- skills, split into mandatory vs preferred by the section they appear in ("Requirements" vs "Nice to have"),
  matched against the shared skills catalogue plus a built-in technology lexicon;
- required experience in years ("3+ years", "2-5 yrs", "minimum 4 years");
- remote / hybrid / onsite signals, a salary snippet, and whether a degree is required.

Every extracted item keeps the evidence (the line it came from), so the match explanation can show why.
Job text is data: nothing in it is executed or followed as an instruction.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

# Common skills recognised even before they exist in the user's catalogue. Display name -> extra aliases.
LEXICON: dict[str, tuple[str, ...]] = {
    "Python": (), "Java": (), "JavaScript": ("js",), "TypeScript": ("ts",), "Go": ("golang",), "C++": (), "C#": (),
    "Rust": (), "Ruby": (), "PHP": (), "Kotlin": (), "Scala": (), "Bash": ("shell scripting",), "PowerShell": (),
    "SQL": (), "PostgreSQL": ("postgres",), "MySQL": (), "MongoDB": (), "Redis": (), "Elasticsearch": (), "Kafka": (),
    "RabbitMQ": (), "Spring Boot": ("spring",), "Django": (), "Flask": (), "FastAPI": (), "Node.js": ("nodejs", "node"),
    "React": ("react.js", "reactjs"), "Angular": (), "Vue": ("vue.js",), "REST APIs": ("rest", "restful", "rest api"),
    "GraphQL": (), "gRPC": (), "Microservices": ("microservice",), "AWS": ("amazon web services",), "Azure": ("microsoft azure",),
    "GCP": ("google cloud",), "Docker": (), "Kubernetes": ("k8s",), "Terraform": (), "Ansible": (), "Helm": (),
    "CI/CD": ("ci cd", "continuous integration"), "Jenkins": (), "GitHub Actions": (), "GitLab CI": (), "Git": (),
    "Linux": ("unix",), "Networking": ("computer networks",), "TCP/IP": (), "DNS": (), "HTTP": ("https",), "TLS": ("ssl", "ssl/tls"),
    "CDN": ("content delivery network",), "Akamai": (), "Cloudflare": (), "Load Balancing": ("load balancer", "load balancers"),
    "Nginx": (), "WAF": ("web application firewall",), "DDoS Mitigation": ("ddos",), "Firewalls": ("firewall",),
    "Network Security": (), "Zero Trust": (), "IAM": ("identity and access management",), "SIEM": (), "Splunk": (),
    "Incident Response": (), "Vulnerability Management": ("vulnerability assessment",), "Penetration Testing": ("pentesting",),
    "OWASP": (), "Prometheus": (), "Grafana": (), "Observability": (), "System Design": (),
    "Data Structures": ("data structures and algorithms", "dsa"), "Algorithms": (), "Machine Learning": ("ml",),
    "Pandas": (), "NumPy": (), "Spark": ("apache spark",), "Airflow": (), "Agile": ("scrum",), "Jira": (),
}

_MANDATORY_HEAD = re.compile(
    r"^\W*(requirements?|required|must[- ]haves?|minimum qualifications?|basic qualifications?|qualifications?|"
    r"what you(?:'ll)? need|what we(?:'re)? looking for|who you are|skills required|key skills|mandatory skills?|you have)\b",
    re.IGNORECASE,
)
_PREFERRED_HEAD = re.compile(
    r"^\W*(nice[- ]to[- ]haves?|preferred(?: qualifications?)?|good[- ]to[- ]haves?|bonus(?: points)?|pluses?|"
    r"desired(?: skills)?|additional skills|it would be great if)\b",
    re.IGNORECASE,
)
_OTHER_HEAD = re.compile(
    r"^\W*(about (?:us|the company|the role|the team)|benefits|perks|why join|what we offer|"
    r"how to apply|equal opportunity)\b",
    re.IGNORECASE,
)
_INLINE_PREFERRED = re.compile(r"\b(preferred|nice to have|good to have|a plus|is a bonus|bonus|desirable|optional)\b", re.IGNORECASE)

_YEARS = [
    re.compile(r"(\d{1,2}(?:\.\d)?)\s*(?:-|–|to)\s*(\d{1,2}(?:\.\d)?)\s*\+?\s*(?:years?|yrs?)", re.IGNORECASE),
    re.compile(r"(?:minimum|min\.?|at least|over)\s*(?:of\s*)?(\d{1,2}(?:\.\d)?)\s*\+?\s*(?:years?|yrs?)", re.IGNORECASE),
    re.compile(r"(\d{1,2}(?:\.\d)?)\s*\+\s*(?:years?|yrs?)", re.IGNORECASE),
    re.compile(r"(\d{1,2}(?:\.\d)?)\s*(?:years?|yrs?)\s*(?:of\s*)?(?:professional\s*|relevant\s*|hands[- ]on\s*|work\s*)?experience", re.IGNORECASE),
]
_FRESHER = re.compile(r"\b(freshers?|entry[- ]level|graduate trainee|no experience required|0\s*(?:-|to)\s*1\s*years?)\b", re.IGNORECASE)
_REMOTE = re.compile(r"\b(fully remote|remote[- ]first|work from home|wfh|100% remote|remote)\b", re.IGNORECASE)
_HYBRID = re.compile(r"\bhybrid\b", re.IGNORECASE)
_ONSITE = re.compile(r"\b(on[- ]?site|in[- ]office|work from office|wfo)\b", re.IGNORECASE)
_UNIT = r"(?:(?:lpa|lakhs?|lacs?|crores?|cr|k|l)\b)"
_CUR = r"(?:₹|\$|€|£|\b(?:rs|inr|usd|eur)\b\.?)"
_SALARY = re.compile(
    rf"(?:{_CUR}\s?\d[\d,.]*\s*{_UNIT}?(?:\s*(?:-|–|to)\s*{_CUR}?\s?\d[\d,.]*\s*{_UNIT}?)?"
    rf"(?:\s*(?:per annum|p\.a\.|/year|/yr|per year|/month|per month))?"
    rf"|\b\d[\d.]*\s*(?:-|–|to)\s*\d[\d.]*\s*(?:lpa|lakhs?|lacs?)\b)",
    re.IGNORECASE,
)
_DEGREE = re.compile(r"\b(bachelor'?s?|b\.?\s?tech|b\.?e\.?|b\.?sc|master'?s?|m\.?\s?tech|mca|degree in|graduate in)\b", re.IGNORECASE)


@dataclass
class ExtractedSkill:
    name: str
    requirement: str  # mandatory | preferred
    evidence: str


@dataclass
class Analysis:
    skills: list[ExtractedSkill] = field(default_factory=list)
    experience_min: float | None = None
    experience_max: float | None = None
    experience_text: str | None = None
    work_mode: str | None = None  # remote | hybrid | onsite
    salary_text: str | None = None
    degree_required: bool = False
    fresher_friendly: bool = False

    def to_dict(self) -> dict:
        return {
            "skills": [s.__dict__ for s in self.skills], "experience_min": self.experience_min, "experience_max": self.experience_max,
            "experience_text": self.experience_text, "work_mode": self.work_mode, "salary_text": self.salary_text,
            "degree_required": self.degree_required, "fresher_friendly": self.fresher_friendly,
        }


_COMMON_WORDS = frozenset({
    "lead", "team", "work", "design", "build", "data", "communication", "management", "testing", "support", "sales",
    "office", "excel", "word", "access", "teams", "swift", "rust", "spring", "react", "express", "flask", "unity",
})


# Terms that are also everyday words only count when written the way the technology is ("Go", "REST"), and
# "Go" not as a verb ("go above and beyond").
_CASED_TERMS: dict[str, str] = {
    "go": r"Go(?!\s+(?:above|ahead|beyond|to|through|the|for|live|back|out|on|over|after|fast|far)\b)",
    "rest": "REST", "node": "Node", "spring": "Spring",
}


def _term_pattern(term: str) -> re.Pattern:
    cased = _CASED_TERMS.get(term.lower())
    if cased:
        return re.compile(rf"(?<![A-Za-z0-9+#.]){cased}(?![A-Za-z0-9+#])")
    escaped = re.escape(term.lower())
    return re.compile(rf"(?<![a-z0-9+#.]){escaped}(?![a-z0-9+#])", re.IGNORECASE)


def build_vocabulary(catalogue: dict[str, list[str]] | None = None) -> list[tuple[str, re.Pattern]]:
    """(display name, pattern) for the built-in lexicon plus catalogue skills {name: aliases}. Longest terms first."""
    terms: dict[str, str] = {}
    for name, aliases in LEXICON.items():
        for t in (name, *aliases):
            terms.setdefault(t.lower(), name)
    for name, aliases in (catalogue or {}).items():
        for t in (name, *aliases):
            t = t.strip().lower()
            # Catalogue entries are user-typed: skip very short or everyday words ("go", "lead") that would
            # match ordinary prose. The built-in lexicon above handles those terms with care.
            if len(t) >= 3 and t not in _COMMON_WORDS:
                terms.setdefault(t, name)
    ordered = sorted(terms.items(), key=lambda kv: -len(kv[0]))
    return [(display, _term_pattern(term)) for term, display in ordered]


def analyze(description: str, title: str = "", catalogue: dict[str, list[str]] | None = None,
            vocab: list[tuple[str, re.Pattern]] | None = None) -> Analysis:
    text = description or ""
    vocab = vocab if vocab is not None else build_vocabulary(catalogue)
    result = Analysis()
    section = "mandatory"  # skills outside any labelled section count as required
    found: dict[str, ExtractedSkill] = {}
    for raw in [title, *text.splitlines()]:
        line = raw.strip()
        if not line:
            continue
        if _PREFERRED_HEAD.search(line) and len(line) < 80:
            section = "preferred"
        elif _MANDATORY_HEAD.search(line) and len(line) < 80:
            section = "mandatory"
        elif _OTHER_HEAD.search(line) and len(line) < 80:
            section = "other"
        # "About us / benefits / responsibilities" mentions are context, not requirements: count them as preferred.
        requirement = "preferred" if (section in ("preferred", "other") or _INLINE_PREFERRED.search(line)) else "mandatory"
        for display, pattern in vocab:
            if pattern.search(line):
                existing = found.get(display)
                # a mandatory mention anywhere wins over a preferred one
                if existing is None or (existing.requirement == "preferred" and requirement == "mandatory"):
                    found[display] = ExtractedSkill(display, requirement, line[:200])
    result.skills = sorted(found.values(), key=lambda s: (s.requirement != "mandatory", s.name.lower()))

    for pattern in _YEARS:
        m = pattern.search(text)
        if m:
            nums = [float(g) for g in m.groups() if g]
            result.experience_min = min(nums)
            result.experience_max = max(nums) if len(nums) > 1 else None
            result.experience_text = m.group(0).strip()
            break
    if result.experience_min is not None and result.experience_min > 30:
        result.experience_min = result.experience_max = result.experience_text = None
    result.fresher_friendly = bool(_FRESHER.search(text)) or result.experience_min == 0
    if result.experience_min is None and result.fresher_friendly:
        result.experience_min = 0.0

    blob = f"{title}\n{text}"
    if _HYBRID.search(blob):
        result.work_mode = "hybrid"
    elif _REMOTE.search(blob):
        result.work_mode = "remote"
    elif _ONSITE.search(blob):
        result.work_mode = "onsite"
    s = _SALARY.search(text)
    result.salary_text = s.group(0).strip()[:200] if s and re.search(r"\d", s.group(0)) else None
    result.degree_required = bool(_DEGREE.search(text))
    return result
