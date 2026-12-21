"""Unit tests for the pure service layer (no database / network needed)."""
import json
from types import SimpleNamespace

import pytest
from docx import Document

from app.services import ai_service, docx_service, resume_service, crypto_service, gmail_service

RESUME = """Jane Doe
Professional Summary
Backend engineer with 5 years of experience building Java and Spring Boot services on AWS.
Technical Skills: Java, Spring Boot, AWS, PostgreSQL, Docker, Python
Experience
Acme Corp - Software Engineer
Built REST APIs in Java and Spring Boot serving 2 million requests per day.
Migrated services to AWS and reduced deployment time.
"""


def test_validation_blocks_new_skills_and_numbers():
    raw = {
        "summary": "Backend engineer experienced with Java, Spring Boot and Kubernetes.",
        "skills": ["Java", "Kubernetes", "AWS", "java"],
        "bullet_rewrites": [
            {"original": "Built REST APIs in Java and Spring Boot serving 2 million requests per day.",
             "rewritten": "Designed REST APIs in Java and Spring Boot serving 2 million requests per day."},
            {"original": "Migrated services to AWS and reduced deployment time.",
             "rewritten": "Migrated services to AWS and cut deployment time by 70%."},
            {"original": "Led a team of ten engineers.", "rewritten": "Led ten engineers."},
        ],
        "keywords_matched": ["Java"], "keywords_missing": ["Kubernetes"],
    }
    clean, rejected = ai_service.validate_customization(raw, RESUME)
    assert clean["skills"] == ["Java", "AWS"]            # Kubernetes dropped, dup removed
    assert clean["summary"] is None                       # Kubernetes in summary -> rejected
    assert len(clean["bullet_rewrites"]) == 1             # only the safe one survives
    reasons = " ".join(r["reason"] for r in rejected)
    assert "kubernetes" in reasons.lower()
    assert "70%" in reasons                               # invented metric caught
    assert "Original line not found" in reasons           # invented bullet caught


def test_validation_accepts_faithful_summary():
    raw = {"summary": "Backend engineer with 5 years of experience building Java and Spring Boot services on AWS.",
           "skills": ["AWS", "Java"], "bullet_rewrites": []}
    clean, rejected = ai_service.validate_customization(raw, RESUME)
    assert clean["summary"] and not rejected


def _make_docx(path):
    d = Document()
    d.add_paragraph("Jane Doe")
    d.add_paragraph("Professional Summary")
    d.add_paragraph("Backend engineer with 5 years of experience building Java and Spring Boot services on AWS.")
    d.add_paragraph("Technical Skills: Java, Spring Boot, AWS, PostgreSQL, Docker, Python")
    p = d.add_paragraph()
    r = p.add_run("Built REST APIs in Java and Spring Boot serving 2 million requests per day.")
    r.bold = True
    d.save(str(path))


def test_docx_in_place_edit_preserves_formatting(tmp_path):
    src, out = tmp_path / "in.docx", tmp_path / "out.docx"
    _make_docx(src)
    clean = {"summary": "Java backend engineer with 5 years of experience on AWS and Spring Boot.",
             "skills": ["AWS", "Python"],
             "bullet_rewrites": [{"original": "Built REST APIs in Java and Spring Boot serving 2 million requests per day.",
                                  "rewritten": "Designed REST APIs in Java and Spring Boot serving 2 million requests per day."}]}
    applied = docx_service.apply_to_docx(src, out, clean)
    assert applied == {"summary": True, "skills": True, "bullets": 1}
    paras = Document(str(out)).paragraphs
    skills = [p.text for p in paras if p.text.startswith("Technical Skills")][0]
    assert skills.startswith("Technical Skills: AWS, Python")
    assert set(skills.split(": ")[1].split(", ")) == {"Java", "Spring Boot", "AWS", "PostgreSQL", "Docker", "Python"}
    bullet = [p for p in paras if p.text.startswith("Designed")][0]
    assert bullet.runs[0].bold is True                    # formatting kept


def test_extract_text_docx_and_pdf_validation(tmp_path):
    f = tmp_path / "r.docx"
    _make_docx(f)
    assert "Spring Boot" in resume_service.extract_text(f, "docx")
    with pytest.raises(resume_service.ResumeError):
        resume_service.validate_upload("evil.pdf", b"MZ\x90\x00", {"pdf", "docx"})
    with pytest.raises(resume_service.ResumeError):
        resume_service.validate_upload("x.exe", b"MZ", {"pdf", "docx"})
    assert resume_service.validate_upload("a.PDF", b"%PDF-1.7", {"pdf", "docx"}) == "pdf"


def test_token_encryption_roundtrip():
    from cryptography.fernet import Fernet
    key = Fernet.generate_key().decode()
    tok = crypto_service.encrypt("refresh-123", key)
    assert tok != "refresh-123" and crypto_service.decrypt(tok, key) == "refresh-123"
    with pytest.raises(crypto_service.CryptoError):
        crypto_service.encrypt("x", None)
    with pytest.raises(crypto_service.CryptoError):
        crypto_service.decrypt(tok, Fernet.generate_key().decode())


def test_mime_building_and_header_injection(tmp_path):
    att = tmp_path / "resume.docx"
    _make_docx(att)
    msg = gmail_service.build_mime("me@x.com", "rec@y.com", "Hello", "Body", cc=["c@z.com"], attachments=[att])
    assert msg["Cc"] == "c@z.com" and any(p.get_filename() == "resume.docx" for p in msg.iter_attachments())
    with pytest.raises(gmail_service.GmailError):
        gmail_service.build_mime("me@x.com", "rec@y.com", "Hi\nBcc: evil@x.com", "Body")
    with pytest.raises(gmail_service.GmailError):
        gmail_service.parse_address_list("ok@x.com, bad address")
    assert gmail_service.parse_address_list("a@x.com; b@y.org") == ["a@x.com", "b@y.org"]


def test_fallback_email_and_unsupported_claims(monkeypatch):
    cand = SimpleNamespace(full_name="Jane Doe", email="j@x.com", phone="555", location="Dallas, TX",
                           experience_years=5, professional_summary="Java dev")
    job = SimpleNamespace(job_title="Java Developer", company_name="Acme", location="Dallas", job_description="Java")
    rec = SimpleNamespace(full_name="Unknown Recruiter")
    s, b = ai_service.fallback_email(cand, job, rec)
    assert "Java Developer" in s and b.startswith("Hi there,")
    # AI email inventing "Kubernetes" must fall back to the template
    monkeypatch.setattr(ai_service, "call_gemini",
                        lambda *a, **k: {"subject": "Hi", "body": "I am an expert in Kubernetes."})
    s2, b2, used_ai = ai_service.generate_email(cand, job, rec, "key", "m", "Java resume")
    assert used_ai is False and "Kubernetes" not in b2
