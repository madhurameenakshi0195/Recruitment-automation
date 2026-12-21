"""Build customized resumes.

DOCX source  -> copy the original and edit paragraphs IN PLACE (keeps fonts, layout, bullets).
PDF source   -> a clean new DOCX is generated (PDF layout cannot be edited reliably).
Optionally converts the result to PDF with LibreOffice when it is installed.
"""

import re
import shutil
import subprocess
from pathlib import Path

from docx import Document

SUMMARY_HEADS = {"summary", "professional summary", "profile", "career summary", "objective"}
SKILL_HEADS = {"skills", "technical skills", "core skills", "key skills", "technical expertise"}


def _set_paragraph_text(paragraph, text):
    """Replace text but keep the formatting of the first run."""
    if paragraph.runs:
        paragraph.runs[0].text = text
        for run in paragraph.runs[1:]:
            run.text = ""
    else:
        paragraph.add_run(text)


def _heading_key(text):
    return re.sub(r"[^a-z ]", "", (text or "").lower()).strip()


def _split_skills(text):
    return [s.strip() for s in re.split(r"[,|•;]", text) if s.strip()]


def apply_to_docx(source_path, out_path, clean):
    """Edit a copy of the DOCX. Returns a dict describing what was actually applied."""
    shutil.copyfile(source_path, out_path)
    doc = Document(str(out_path))
    paras = doc.paragraphs
    applied = {"summary": False, "skills": False, "bullets": 0}

    # --- bullets (exact-line replacement)
    rewrites = {re.sub(r"\s+", " ", b["original"]).strip().lower(): b["rewritten"]
                for b in clean.get("bullet_rewrites", [])}
    for p in paras:
        key = re.sub(r"\s+", " ", p.text).strip().lower()
        key = re.sub(r"^[•\-\u2022\*]\s*", "", key)
        for orig_key, new in rewrites.items():
            if key and re.sub(r"^[•\-\u2022\*]\s*", "", orig_key) == key:
                _set_paragraph_text(p, new)
                applied["bullets"] += 1
                break

    # --- summary: paragraph under a summary heading
    if clean.get("summary"):
        for i, p in enumerate(paras):
            if _heading_key(p.text) in SUMMARY_HEADS:
                j = i + 1
                while j < len(paras) and not paras[j].text.strip():
                    j += 1
                if j < len(paras) and len(paras[j].text.split()) > 8:
                    _set_paragraph_text(paras[j], clean["summary"])
                    applied["summary"] = True
                break

    # --- skills: reorder the existing comma-separated line, never add
    if clean.get("skills"):
        for i, p in enumerate(paras):
            text = p.text.strip()
            label, _, rest = text.partition(":")
            same_line = bool(rest.strip()) and _heading_key(label) in SKILL_HEADS
            if same_line:
                target, prefix, existing = p, label + ": ", _split_skills(rest)
            elif _heading_key(text) in SKILL_HEADS and i + 1 < len(paras):
                target, prefix, existing = paras[i + 1], "", _split_skills(paras[i + 1].text)
            else:
                continue
            if len(existing) < 2:
                continue
            lower = {s.lower(): s for s in existing}
            ordered = [lower[s.lower()] for s in clean["skills"] if s.lower() in lower]
            rest_items = [s for s in existing if s not in ordered]
            if ordered:
                _set_paragraph_text(target, prefix + ", ".join(ordered + rest_items))
                applied["skills"] = True
            break

    doc.save(str(out_path))
    return applied


def build_new_docx(candidate, resume_text, clean, out_path):
    """Used when the source is a PDF: produce a clean, ATS-friendly DOCX."""
    doc = Document()
    doc.add_heading(candidate.full_name, level=0)
    contact = " | ".join(x for x in [candidate.email, candidate.phone, candidate.location] if x)
    if contact:
        doc.add_paragraph(contact)

    text = resume_text
    for b in clean.get("bullet_rewrites", []):
        text = text.replace(b["original"], b["rewritten"])

    if clean.get("summary"):
        doc.add_heading("Summary", level=1)
        doc.add_paragraph(clean["summary"])
    if clean.get("skills"):
        doc.add_heading("Skills", level=1)
        doc.add_paragraph(", ".join(clean["skills"]))

    doc.add_heading("Experience & Details", level=1)
    for line in text.splitlines():
        if line.strip():
            doc.add_paragraph(line.strip())
    doc.save(str(out_path))
    return {"summary": bool(clean.get("summary")), "skills": bool(clean.get("skills")),
            "bullets": len(clean.get("bullet_rewrites", []))}


def convert_to_pdf(docx_path):
    """Return PDF path or None if LibreOffice is unavailable / fails."""
    soffice = shutil.which("soffice") or shutil.which("libreoffice")
    if not soffice:
        return None
    docx_path = Path(docx_path)
    try:
        subprocess.run(
            [soffice, "--headless", "--convert-to", "pdf", "--outdir", str(docx_path.parent), str(docx_path)],
            check=True, capture_output=True, timeout=90,
        )
    except (subprocess.SubprocessError, OSError):
        return None
    pdf = docx_path.with_suffix(".pdf")
    return str(pdf) if pdf.exists() else None
