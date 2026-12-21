"""Integration tests for the outreach workflow (SQLite in-memory, Gmail mocked).

NOTE: written but NOT yet executed by the author (the build sandbox had no Flask-SQLAlchemy).
Run locally:  pytest -q
"""
import os
from datetime import datetime, timezone

import pytest
from cryptography.fernet import Fernet

os.environ.setdefault("SECRET_KEY", "test")
os.environ.setdefault("LINKEDIN_CLIENT_ID", "x")
os.environ.setdefault("LINKEDIN_CLIENT_SECRET", "x")
os.environ["DATABASE_URL"] = "sqlite://"


@pytest.fixture()
def app(tmp_path):
    from app import create_app, db
    from app.config import Config
    Config.UPLOAD_FOLDER = tmp_path / "up"
    Config.GENERATED_FOLDER = tmp_path / "gen"
    Config.TOKEN_ENCRYPTION_KEY = Fernet.generate_key().decode()
    Config.GEMINI_API_KEY = None            # forces the deterministic email template
    Config.MIN_SECONDS_BETWEEN_SENDS = 0
    Config.DAILY_SEND_LIMIT = 2
    app = create_app()
    app.config["TESTING"] = True
    with app.app_context():
        db.create_all()
        yield app
        db.session.remove()


@pytest.fixture()
def seeded(app, tmp_path):
    from app import db
    from app.models import Candidate, GmailAccount, JobOpportunity, Recruiter, Resume
    from app.services import crypto_service
    from docx import Document

    f = tmp_path / "r.docx"
    d = Document(); d.add_paragraph("Jane Doe Java developer"); d.save(str(f))

    cand = Candidate(full_name="Jane Doe", email="jane@x.com")
    rec = Recruiter(full_name="Bob", email="bob@acme.com")
    db.session.add_all([cand, rec]); db.session.flush()
    jobs = [JobOpportunity(job_title=f"Java Developer {i}", location="Dallas, TX", source_platform="t",
                           source_url=f"https://x.test/{i}", is_relevant=True, recruiter_id=rec.id) for i in range(3)]
    db.session.add_all(jobs)
    db.session.add(Resume(candidate_id=cand.id, original_filename="r.docx", stored_filename="r.docx",
                          file_path=str(f), file_type="docx", extracted_text="Java", is_primary=True))
    key = app.config["TOKEN_ENCRYPTION_KEY"]
    db.session.add(GmailAccount(candidate_id=cand.id, email="jane@gmail.com",
                                refresh_token_enc=crypto_service.encrypt("rt", key)))
    db.session.commit()
    return cand, jobs


def _mock_gmail(monkeypatch):
    from app.services import gmail_service
    sent = []
    monkeypatch.setattr(gmail_service, "refresh_access_token",
                        lambda rt, cfg: ("at", datetime(2999, 1, 1, tzinfo=timezone.utc)))
    monkeypatch.setattr(gmail_service, "send_message",
                        lambda tok, msg: (sent.append(msg) or (f"m{len(sent)}", f"t{len(sent)}")))
    return sent


def test_cannot_send_without_approval(app, seeded, monkeypatch):
    from app.services import outreach_service as svc
    _mock_gmail(monkeypatch)
    cand, jobs = seeded
    camp = svc.create_draft(cand.id, jobs[0].id)
    with pytest.raises(svc.OutreachError):
        svc.send(camp.id)


def test_full_flow_and_duplicate_prevention(app, seeded, monkeypatch):
    from app.services import outreach_service as svc
    sent = _mock_gmail(monkeypatch)
    cand, jobs = seeded
    camp = svc.create_draft(cand.id, jobs[0].id)
    svc.approve(camp)
    done = svc.send(camp.id)
    assert done.status == "sent" and done.gmail_message_id == "m1" and len(sent) == 1
    with pytest.raises(svc.OutreachError):          # same job again
        svc.create_draft(cand.id, jobs[0].id)
    with pytest.raises(svc.OutreachError):          # same recruiter inside cool-down
        svc.create_draft(cand.id, jobs[1].id)
    with pytest.raises(svc.OutreachError):          # cannot re-send a sent campaign
        svc.send(camp.id)
    assert len(sent) == 1


def test_edit_after_approval_requires_reapproval(app, seeded):
    from app.services import outreach_service as svc
    cand, jobs = seeded
    camp = svc.approve(svc.create_draft(cand.id, jobs[0].id))
    svc.update_draft(camp, {"email_subject": "New subject"})
    assert camp.status == "draft" and camp.is_approved is False


def test_analytics_counts(app, seeded, monkeypatch):
    from app.services import analytics_service, outreach_service as svc
    _mock_gmail(monkeypatch)
    cand, jobs = seeded
    svc.send(svc.approve(svc.create_draft(cand.id, jobs[0].id)).id)
    s = analytics_service.summary()
    assert s["emails_sent"] == 1 and s["recruiters_contacted"] == 1 and s["opportunities_discovered"] == 3
    assert "Emails sent" in analytics_service.render_report_html(s)
