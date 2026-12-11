"""Tailored resume content, ATS keyword report and DOCX/PDF rendering.

Honesty rules (tested):
- Content comes only from the verified profile. Tailoring means selecting and ordering what is already there
  (skills that match the job first, most relevant bullets and projects first). Nothing is invented.
- Skills at the "learning" level are never listed as resume skills.
- Expired certifications are left out; unverified ones are listed as the user entered them (no "verified" claim).
- The ATS report separates job keywords that are in the resume, on the profile but not shown, and missing from
  the profile entirely. Missing ones are reported as gaps to learn, never added.
"""

from __future__ import annotations

import re
from datetime import date
from typing import Any

RESUME_LEVELS = ("verified", "practical_exposure")
PROVENANCE = "Built only from your CareerPilot profile. Nothing was added that isn't on your profile."


def _hits(text: str, keywords: list[str]) -> int:
    low = (text or "").lower()
    return sum(1 for k in keywords if re.search(rf"(?<![a-z0-9+#]){re.escape(k.lower())}(?![a-z0-9+#])", low))


def _fmt_date(d: date | str | None) -> str | None:
    if d is None:
        return None
    if isinstance(d, str):
        return d[:7]
    return d.strftime("%b %Y")


def build_content(profile: dict[str, Any], job: dict[str, Any] | None, today: date) -> dict[str, Any]:
    """profile: {header, summary, skills:[{name,level}], experience:[...], projects:[...], certifications:[...], education:[...]}
    job: {id, title, company, keywords:[str]} or None for a general resume."""
    keywords = [k for k in (job or {}).get("keywords", []) if k]
    kw_low = {k.lower() for k in keywords}

    skills = [s for s in profile.get("skills", []) if s.get("level") in RESUME_LEVELS]
    skills.sort(key=lambda s: (s["name"].lower() not in kw_low, s.get("level") != "verified", s["name"].lower()))

    experience = []
    for e in profile.get("experience", []):
        bullets = sorted(e.get("highlights") or [], key=lambda b: -_hits(b, keywords))
        experience.append({
            "company": e["company"], "title": e["title"], "location": e.get("location"), "employment_type": e.get("employment_type"),
            "start": _fmt_date(e.get("start_date")), "end": "Present" if e.get("is_current") or not e.get("end_date") else _fmt_date(e.get("end_date")),
            "bullets": bullets, "summary": e.get("description"),
        })

    projects = []
    for p in profile.get("projects", []):
        text = " ".join([p.get("name", ""), p.get("description") or "", " ".join(p.get("technologies") or []),
                         " ".join(p.get("skills") or []), " ".join(p.get("outcomes") or []), " ".join(p.get("highlights") or [])])
        projects.append({
            "name": p["name"], "description": p.get("description"), "technologies": p.get("technologies") or [],
            "bullets": [*(p.get("outcomes") or []), *(p.get("highlights") or [])], "url": p.get("url"),
            "_score": _hits(text, keywords) + (1 if p.get("is_featured") else 0),
        })
    projects.sort(key=lambda p: -p["_score"])
    for p in projects:
        p.pop("_score")

    certifications = []
    for c in profile.get("certifications", []):
        exp = c.get("expiry_date")
        if exp and (exp if isinstance(exp, date) else date.fromisoformat(str(exp))) < today:
            continue  # expired credentials are not presented as current
        certifications.append({"name": c["name"], "issuer": c.get("issuer"), "issued": _fmt_date(c.get("issue_date")),
                               "expires": _fmt_date(exp), "credential_url": c.get("credential_url")})

    education = [{"institution": e["institution"], "degree": e["degree"], "field": e.get("field_of_study"),
                  "start": _fmt_date(e.get("start_date")), "end": _fmt_date(e.get("end_date")), "grade": e.get("grade")}
                 for e in profile.get("education", [])]

    return {
        "header": profile.get("header", {}),
        "summary": profile.get("summary") or "",
        "skills": [{"name": s["name"], "level": s["level"]} for s in skills],
        "experience": experience,
        "projects": projects[:4],
        "certifications": certifications,
        "education": education,
        "target": {"job_id": str(job["id"]), "title": job.get("title"), "company": job.get("company")} if job else None,
        "provenance": PROVENANCE,
    }


def resume_text(content: dict[str, Any]) -> str:
    parts = [content.get("summary") or "", " ".join(s["name"] for s in content.get("skills", []))]
    for e in content.get("experience", []):
        parts += [e.get("title") or "", e.get("summary") or "", *e.get("bullets", [])]
    for p in content.get("projects", []):
        parts += [p.get("name") or "", p.get("description") or "", " ".join(p.get("technologies", [])), *p.get("bullets", [])]
    parts += [c["name"] for c in content.get("certifications", [])]
    return "\n".join(parts)


def ats_report(content: dict[str, Any], job_skills: list[dict], profile_skill_levels: dict[str, str]) -> dict[str, Any]:
    """job_skills: [{name, requirement}]; profile_skill_levels: {normalized name: level}."""
    text = resume_text(content)
    rows = []
    for s in job_skills:
        name = s["name"]
        level = profile_skill_levels.get(name.lower())
        if _hits(text, [name]):
            status = "in_resume"
        elif level in RESUME_LEVELS:
            status = "on_profile_not_shown"
        elif level == "learning":
            status = "learning_only"
        else:
            status = "not_on_profile"
        rows.append({"name": name, "requirement": s.get("requirement", "mandatory"), "status": status, "level": level})
    weight = {"mandatory": 2, "preferred": 1}
    total = sum(weight.get(r["requirement"], 1) for r in rows)
    covered = sum(weight.get(r["requirement"], 1) for r in rows if r["status"] == "in_resume")
    return {
        "coverage": round(100.0 * covered / total, 1) if total else None,
        "keywords": rows,
        "advice": [
            *(f"\"{r['name']}\" is on your profile but not visible in this resume. Mention it where you actually used it."
              for r in rows if r["status"] == "on_profile_not_shown"),
            *(f"\"{r['name']}\" is required but missing from your profile. Don't add it; consider learning it."
              for r in rows if r["status"] == "not_on_profile" and r["requirement"] == "mandatory"),
        ],
        "note": "Keyword coverage helps automated screening; it is not a prediction of shortlisting.",
    }


# ------------------------------------------------------------------ rendering (python-docx / ReportLab)
def _lines(content: dict[str, Any]) -> list[tuple[str, str]]:
    """Flatten to (style, text) for both renderers: h (heading), t (title line), p (paragraph), b (bullet)."""
    out: list[tuple[str, str]] = []
    h = content.get("header", {})
    out.append(("name", h.get("name") or ""))
    contact = " | ".join(x for x in [h.get("email"), h.get("phone"), h.get("location"), *(h.get("links") or [])] if x)
    if contact:
        out.append(("p", contact))
    if h.get("headline"):
        out.append(("p", h["headline"]))
    if content.get("summary"):
        out += [("h", "Summary"), ("p", content["summary"])]
    if content.get("skills"):
        out += [("h", "Skills"), ("p", ", ".join(s["name"] for s in content["skills"]))]
    if content.get("experience"):
        out.append(("h", "Experience"))
        for e in content["experience"]:
            dates = " – ".join(x for x in [e.get("start"), e.get("end")] if x)
            out.append(("t", f"{e['title']}, {e['company']}" + (f" ({e['location']})" if e.get("location") else "") + (f"  ·  {dates}" if dates else "")))
            if e.get("summary") and not e.get("bullets"):
                out.append(("p", e["summary"]))
            out += [("b", b) for b in e.get("bullets", [])]
    if content.get("projects"):
        out.append(("h", "Projects"))
        for p in content["projects"]:
            tech = f"  ·  {', '.join(p['technologies'])}" if p.get("technologies") else ""
            out.append(("t", p["name"] + tech))
            if p.get("description"):
                out.append(("p", p["description"]))
            out += [("b", b) for b in p.get("bullets", [])]
    if content.get("certifications"):
        out.append(("h", "Certifications"))
        out += [("b", c["name"] + (f", {c['issuer']}" if c.get("issuer") else "") + (f" ({c['issued']})" if c.get("issued") else ""))
                for c in content["certifications"]]
    if content.get("education"):
        out.append(("h", "Education"))
        for e in content["education"]:
            dates = " – ".join(x for x in [e.get("start"), e.get("end")] if x)
            out.append(("t", f"{e['degree']}" + (f" in {e['field']}" if e.get("field") else "") + f", {e['institution']}" + (f"  ·  {dates}" if dates else "")))
            if e.get("grade"):
                out.append(("p", f"Grade: {e['grade']}"))
    return out


def render_docx(content: dict[str, Any], path: str) -> None:
    from docx import Document  # python-docx (in requirements.txt)
    from docx.shared import Pt

    doc = Document()
    style = doc.styles["Normal"]
    style.font.name = "Calibri"
    style.font.size = Pt(10.5)
    for kind, text in _lines(content):
        if kind == "name":
            doc.add_heading(text, level=0)
        elif kind == "h":
            doc.add_heading(text, level=1)
        elif kind == "t":
            doc.add_paragraph().add_run(text).bold = True
        elif kind == "b":
            doc.add_paragraph(text, style="List Bullet")
        else:
            doc.add_paragraph(text)
    doc.save(path)


def render_pdf(content: dict[str, Any], path: str) -> None:
    from xml.sax.saxutils import escape

    from reportlab.lib.pagesizes import A4  # ReportLab (in requirements.txt)
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import mm
    from reportlab.platypus import ListFlowable, ListItem, Paragraph, SimpleDocTemplate, Spacer

    ss = getSampleStyleSheet()
    styles = {
        "name": ParagraphStyle("name", parent=ss["Title"], fontSize=18, spaceAfter=4),
        "h": ParagraphStyle("h", parent=ss["Heading2"], fontSize=12, spaceBefore=8, spaceAfter=3),
        "t": ParagraphStyle("t", parent=ss["Normal"], fontName="Helvetica-Bold", fontSize=10, spaceBefore=4),
        "p": ParagraphStyle("p", parent=ss["Normal"], fontSize=10, leading=13),
    }
    story: list = []
    bullets: list = []

    def flush():
        if bullets:
            story.append(ListFlowable([ListItem(Paragraph(escape(b), styles["p"])) for b in bullets], bulletType="bullet", leftIndent=12))
            bullets.clear()

    for kind, text in _lines(content):
        if kind == "b":
            bullets.append(text)
            continue
        flush()
        story.append(Paragraph(escape(text), styles.get(kind, styles["p"])))
    flush()
    story.append(Spacer(1, 2 * mm))
    SimpleDocTemplate(path, pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm, topMargin=15 * mm, bottomMargin=15 * mm,
                      title="Resume", author=content.get("header", {}).get("name") or "").build(story)
