"""Gemini integration + the anti-fabrication guard for resume customization.

The model is only allowed to REORDER / RE-PHRASE what is already in the resume.
Everything it returns is validated against the original resume text; anything
that introduces a new skill, tool, number or company is rejected and reported.
"""

import json
import re

import requests

GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"


class AIError(Exception):
    pass


# ---------------------------------------------------------------- Gemini call

def call_gemini(prompt, api_key, model="gemini-2.5-flash", json_output=True, timeout=60):
    if not api_key:
        raise AIError("GEMINI_API_KEY is not configured")

    body = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": 0.2},
    }
    if json_output:
        body["generationConfig"]["responseMimeType"] = "application/json"

    try:
        resp = requests.post(
            GEMINI_URL.format(model=model),
            headers={"x-goog-api-key": api_key, "Content-Type": "application/json"},
            json=body,
            timeout=timeout,
        )
    except requests.RequestException as exc:
        raise AIError(f"Could not reach Gemini: {exc.__class__.__name__}")

    if not resp.ok:
        raise AIError(f"Gemini returned HTTP {resp.status_code}")

    try:
        text = resp.json()["candidates"][0]["content"]["parts"][0]["text"]
    except (KeyError, IndexError, ValueError):
        raise AIError("Unexpected Gemini response format")

    if not json_output:
        return text.strip()

    return parse_json_loose(text)


def parse_json_loose(text):
    text = (text or "").strip()
    text = re.sub(r"^```(?:json)?|```$", "", text, flags=re.MULTILINE).strip()
    try:
        return json.loads(text)
    except ValueError:
        raise AIError("Gemini did not return valid JSON")


# ------------------------------------------------------------------- prompts

def build_customization_prompt(resume_text, job_title, job_description, required_skills=""):
    return f"""You tailor an existing resume to a job posting WITHOUT inventing anything.

STRICT RULES
- Use ONLY facts, skills, tools, employers, dates and numbers present in RESUME.
- Never add a skill, tool, certification, employer, metric or responsibility that is not in RESUME.
- "skills" must be a reordering/subset of skills already listed in RESUME, most relevant first.
- Each "bullet_rewrites" item: "original" must be copied EXACTLY from RESUME; "rewritten" may only
  rephrase it to use the job's wording where the resume already supports it.
- "summary" is a 2-3 sentence professional summary built only from RESUME facts.
- "keywords_missing" lists important job keywords the resume does NOT support (do not add them).

Return JSON: {{"summary": str, "skills": [str], "bullet_rewrites": [{{"original": str, "rewritten": str}}],
"keywords_matched": [str], "keywords_missing": [str]}}

JOB TITLE: {job_title}
JOB REQUIRED SKILLS: {required_skills}
JOB DESCRIPTION:
{job_description[:6000]}

RESUME:
{resume_text[:12000]}
"""


# ------------------------------------------------------------ safety guard

_WORD = re.compile(r"[A-Za-z][A-Za-z0-9+#./_-]*|\d+(?:[.,]\d+)?%?")


def _norm(s):
    return re.sub(r"\s+", " ", (s or "").strip().lower())


def _tech_tokens(text):
    """Tokens that look like skills/tools/numbers (the things worth policing)."""
    out = set()
    for tok in _WORD.findall(text or ""):
        t = tok.lower().strip(".,/-_")
        if not t:
            continue
        looks_special = (
            any(ch.isdigit() for ch in tok)
            or any(ch in tok for ch in "+#./")
            or (tok[0].isupper() and any(c.isupper() for c in tok[1:]))  # AWS, GraphQL, PostgreSQL
            or tok.isupper()
        )
        if looks_special:
            out.add(t)
    return out


def _novel_terms(candidate_text, source_text):
    source_norm = _norm(source_text)
    source_tokens = {t.lower().strip(".,/-_") for t in _WORD.findall(source_text or "")}
    novel = []
    for tok in _tech_tokens(candidate_text):
        if tok in source_tokens or tok in source_norm:
            continue
        novel.append(tok)
    return sorted(novel)


def validate_customization(raw, resume_text, original_skills=None):
    """Return (clean, rejected). `clean` is safe to apply to the resume."""
    rejected = []
    if not isinstance(raw, dict):
        raise AIError("Customization result must be a JSON object")

    resume_norm = _norm(resume_text)
    clean = {"summary": None, "skills": [], "bullet_rewrites": [],
             "keywords_matched": [], "keywords_missing": []}

    # Skills: must already exist in the resume.
    seen = set()
    for skill in raw.get("skills") or []:
        if not isinstance(skill, str) or not skill.strip():
            continue
        s = skill.strip()
        if _norm(s) in seen:
            continue
        if _norm(s) in resume_norm:
            clean["skills"].append(s)
            seen.add(_norm(s))
        else:
            rejected.append({"type": "skill", "value": s, "reason": "Not found in original resume"})

    # Summary: no new tools/numbers.
    summary = raw.get("summary")
    if isinstance(summary, str) and summary.strip():
        novel = _novel_terms(summary, resume_text)
        if novel:
            rejected.append({"type": "summary", "value": summary.strip(),
                             "reason": "Introduces terms not in resume: " + ", ".join(novel)})
        else:
            clean["summary"] = summary.strip()

    # Bullets: original must exist verbatim; rewrite may not add terms/numbers.
    for item in raw.get("bullet_rewrites") or []:
        if not isinstance(item, dict):
            continue
        orig, new = item.get("original"), item.get("rewritten")
        if not isinstance(orig, str) or not isinstance(new, str) or not new.strip():
            continue
        if _norm(orig) not in resume_norm:
            rejected.append({"type": "bullet", "value": new, "reason": "Original line not found in resume"})
            continue
        novel = _novel_terms(new, resume_text)
        if novel:
            rejected.append({"type": "bullet", "value": new,
                             "reason": "Introduces terms not in resume: " + ", ".join(novel)})
            continue
        clean["bullet_rewrites"].append({"original": orig.strip(), "rewritten": new.strip()})

    for key in ("keywords_matched", "keywords_missing"):
        vals = raw.get(key) or []
        clean[key] = [v.strip() for v in vals if isinstance(v, str) and v.strip()][:40]

    return clean, rejected


def customize_resume(resume_text, job, api_key, model):
    prompt = build_customization_prompt(
        resume_text, job.job_title, job.job_description or "", job.required_skills or ""
    )
    raw = call_gemini(prompt, api_key, model, json_output=True)
    return validate_customization(raw, resume_text)


# --------------------------------------------------------------- email copy

def fallback_email(candidate, job, recruiter):
    """Deterministic email used when Gemini is unavailable. Nothing invented."""
    first = (recruiter.full_name or "").split()[0] if recruiter.full_name and \
        recruiter.full_name != "Unknown Recruiter" else "there"
    subject = f"{job.job_title} – {candidate.full_name}"
    exp = f"{float(candidate.experience_years):g} years of experience" if candidate.experience_years else "relevant experience"
    body = (
        f"Hi {first},\n\n"
        f"I came across your posting for the {job.job_title} role"
        f"{' at ' + job.company_name if job.company_name else ''} and I'm interested. "
        f"I have {exp}"
        f"{' and I am based in ' + candidate.location if candidate.location else ''}. "
        f"My tailored resume is attached for your review.\n\n"
        f"Please let me know if you'd like to set up a quick call.\n\n"
        f"Best regards,\n{candidate.full_name}\n"
        f"{candidate.phone or ''}\n{candidate.email}\n"
    )
    return subject, body.strip() + "\n"


def generate_email(candidate, job, recruiter, api_key, model, resume_text=""):
    """Try Gemini; fall back to the template. Returns (subject, body, used_ai)."""
    if not api_key:
        return (*fallback_email(candidate, job, recruiter), False)

    prompt = f"""Write a short, professional cold email from a job candidate to a recruiter.
Use ONLY the facts below. Do not invent experience, skills, employers, or numbers.
Keep it under 130 words. Mention the resume is attached. Plain text, no markdown.
Return JSON: {{"subject": str, "body": str}}

CANDIDATE: {candidate.full_name}, {candidate.location or ''}, {candidate.experience_years or ''} years,
phone {candidate.phone or ''}, email {candidate.email}
CANDIDATE SUMMARY: {(candidate.professional_summary or '')[:800]}
RESUME EXCERPT: {resume_text[:1500]}
JOB: {job.job_title} at {job.company_name or 'the company'} ({job.location})
JOB DESCRIPTION: {(job.job_description or '')[:1500]}
RECRUITER NAME: {recruiter.full_name}
"""
    try:
        data = call_gemini(prompt, api_key, model)
        subject, body = data.get("subject"), data.get("body")
        if not isinstance(subject, str) or not isinstance(body, str) or not body.strip():
            raise AIError("Incomplete email from model")
        source = " ".join([resume_text, candidate.professional_summary or "", job.job_description or "",
                           candidate.full_name, candidate.location or "", candidate.email,
                           candidate.phone or "", job.job_title, job.company_name or "",
                           str(candidate.experience_years or "")])
        if _novel_terms(body, source):
            raise AIError("Email contained unsupported claims")
        return subject.strip()[:300], body.strip() + "\n", True
    except AIError:
        return (*fallback_email(candidate, job, recruiter), False)
