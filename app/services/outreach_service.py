"""Outreach workflow: draft -> (preview/edit) -> approved -> sending -> sent | failed.

Safety rules enforced here (not just in the UI):
  * never sends unless status == "approved" (manual approval)
  * one outreach per candidate+job+recruiter (DB unique constraint + check)
  * cool-down: same candidate cannot email the same recruiter address twice within N days
  * daily send limit and minimum spacing between sends
  * atomic approved->sending claim, so a double click cannot send twice
"""

import json
from datetime import datetime, timedelta, timezone

from flask import current_app
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError

from app import db
from app.models import (Candidate, EmailActivity, GmailAccount, JobOpportunity,
                        OutreachCampaign, Recruiter, Resume)
from app.services import ai_service, crypto_service, gmail_service
from app.services.audit_service import audit


class OutreachError(Exception):
    def __init__(self, message, status=400):
        super().__init__(message)
        self.status = status


def _now():
    return datetime.now(timezone.utc)


def _start_of_today():
    n = _now()
    return n.replace(hour=0, minute=0, second=0, microsecond=0)


def best_resume_for(candidate_id, job_id):
    """Prefer a customized resume for this job, else the primary, else newest original."""
    r = Resume.query.filter_by(candidate_id=candidate_id, job_opportunity_id=job_id,
                               resume_type="customized").order_by(Resume.id.desc()).first()
    if r:
        return r
    r = Resume.query.filter_by(candidate_id=candidate_id, is_primary=True).first()
    return r or Resume.query.filter_by(candidate_id=candidate_id).order_by(Resume.id.desc()).first()


def attachment_path(resume):
    """Send the PDF when one exists, otherwise the DOCX/PDF original."""
    return resume.pdf_path or resume.file_path


def check_duplicates(candidate_id, recruiter):
    days = current_app.config["RECRUITER_COOLDOWN_DAYS"]
    since = _now() - timedelta(days=days)
    if not recruiter.email:
        return
    recent = (OutreachCampaign.query.join(Recruiter, Recruiter.id == OutreachCampaign.recruiter_id)
              .filter(OutreachCampaign.candidate_id == candidate_id,
                      func.lower(Recruiter.email) == recruiter.email.lower(),
                      OutreachCampaign.status.in_(["sent", "sending"]),
                      OutreachCampaign.sent_at >= since).first())
    if recent:
        raise OutreachError(
            f"This candidate already emailed {recruiter.email} within the last {days} days", 409)


def create_draft(candidate_id, job_id, resume_id=None, cc=None, bcc=None):
    candidate = db.session.get(Candidate, candidate_id)
    job = db.session.get(JobOpportunity, job_id)
    if not candidate or not job:
        raise OutreachError("Candidate or job not found", 404)
    if not job.is_relevant:
        raise OutreachError("This job was filtered out as not relevant", 400)
    recruiter = job.recruiter
    if not recruiter or not recruiter.email:
        raise OutreachError("This job has no recruiter email to contact", 400)

    existing = OutreachCampaign.query.filter_by(
        candidate_id=candidate_id, job_opportunity_id=job_id, recruiter_id=recruiter.id).first()
    if existing:
        raise OutreachError(f"Outreach already exists for this candidate/job (id {existing.id})", 409)
    check_duplicates(candidate_id, recruiter)

    resume = db.session.get(Resume, resume_id) if resume_id else best_resume_for(candidate_id, job_id)
    if not resume or resume.candidate_id != candidate_id:
        raise OutreachError("Upload a resume for this candidate first", 400)

    try:
        cc_list = gmail_service.parse_address_list(cc)
        bcc_list = gmail_service.parse_address_list(bcc)
    except gmail_service.GmailError as exc:
        raise OutreachError(str(exc), 400)

    cfg = current_app.config
    subject, body, used_ai = ai_service.generate_email(
        candidate, job, recruiter, cfg.get("GEMINI_API_KEY"), cfg.get("GEMINI_MODEL"),
        resume.extracted_text or "")

    camp = OutreachCampaign(
        candidate_id=candidate_id, job_opportunity_id=job_id, recruiter_id=recruiter.id,
        resume_id=resume.id, email_subject=subject, email_body=body,
        cc=", ".join(cc_list) or None, bcc=", ".join(bcc_list) or None, status="draft")
    db.session.add(camp)
    try:
        db.session.flush()
    except IntegrityError:
        db.session.rollback()
        raise OutreachError("Outreach already exists for this candidate/job", 409)
    db.session.add(EmailActivity(campaign_id=camp.id, activity_type="draft_created",
                                 subject=subject, message="AI draft" if used_ai else "Template draft"))
    audit("outreach.draft", "campaign", camp.id, f"ai={used_ai}")
    db.session.commit()
    return camp


def update_draft(camp, data):
    if camp.status not in ("draft", "approved"):
        raise OutreachError(f"Cannot edit a campaign that is {camp.status}", 409)
    if "email_subject" in data:
        s = (data["email_subject"] or "").strip()
        if not s or "\n" in s or "\r" in s:
            raise OutreachError("Subject is required and must be a single line")
        camp.email_subject = s[:300]
    if "email_body" in data:
        b = (data["email_body"] or "").strip()
        if not b:
            raise OutreachError("Body cannot be empty")
        camp.email_body = b
    try:
        if "cc" in data:
            camp.cc = ", ".join(gmail_service.parse_address_list(data["cc"])) or None
        if "bcc" in data:
            camp.bcc = ", ".join(gmail_service.parse_address_list(data["bcc"])) or None
    except gmail_service.GmailError as exc:
        raise OutreachError(str(exc))
    if "resume_id" in data:
        r = db.session.get(Resume, data["resume_id"])
        if not r or r.candidate_id != camp.candidate_id:
            raise OutreachError("Resume does not belong to this candidate")
        camp.resume_id = r.id
    # any edit after approval requires re-approval
    camp.status, camp.is_approved, camp.approved_at = "draft", False, None
    audit("outreach.edit", "campaign", camp.id)
    db.session.commit()
    return camp


def approve(camp):
    if camp.status != "draft":
        raise OutreachError(f"Only drafts can be approved (this one is {camp.status})", 409)
    if not camp.resume_id:
        raise OutreachError("Attach a resume before approving")
    camp.status, camp.is_approved, camp.approved_at = "approved", True, _now()
    db.session.add(EmailActivity(campaign_id=camp.id, activity_type="approved", subject=camp.email_subject))
    audit("outreach.approve", "campaign", camp.id)
    db.session.commit()
    return camp


def _access_token(account):
    cfg = current_app.config
    key = cfg["TOKEN_ENCRYPTION_KEY"]
    now = _now()
    if account.access_token_enc and account.access_token_expires_at and account.access_token_expires_at > now:
        return crypto_service.decrypt(account.access_token_enc, key)
    refresh = crypto_service.decrypt(account.refresh_token_enc, key)
    token, expires = gmail_service.refresh_access_token(refresh, cfg)
    account.access_token_enc = crypto_service.encrypt(token, key)
    account.access_token_expires_at = expires
    db.session.commit()
    return token


def send(camp_id):
    cfg = current_app.config
    camp = db.session.get(OutreachCampaign, camp_id)
    if not camp:
        raise OutreachError("Campaign not found", 404)
    if camp.status != "approved" or not camp.is_approved:
        raise OutreachError("Campaign must be approved before sending", 409)

    account = GmailAccount.query.filter_by(candidate_id=camp.candidate_id).first()
    if not account:
        raise OutreachError("Connect this candidate's Gmail account first", 400)

    # --- limits
    sent_today = OutreachCampaign.query.filter(
        OutreachCampaign.candidate_id == camp.candidate_id,
        OutreachCampaign.status == "sent", OutreachCampaign.sent_at >= _start_of_today()).count()
    if sent_today >= cfg["DAILY_SEND_LIMIT"]:
        raise OutreachError(f"Daily send limit ({cfg['DAILY_SEND_LIMIT']}) reached", 429)
    last = (db.session.query(func.max(OutreachCampaign.sent_at))
            .filter(OutreachCampaign.candidate_id == camp.candidate_id).scalar())
    if last:
        if last.tzinfo is None:
            last = last.replace(tzinfo=timezone.utc)
        wait = cfg["MIN_SECONDS_BETWEEN_SENDS"] - (_now() - last).total_seconds()
        if wait > 0:
            raise OutreachError(f"Please wait {int(wait) + 1}s between sends", 429)
    check_duplicates(camp.candidate_id, camp.recruiter)

    resume = db.session.get(Resume, camp.resume_id)
    path = attachment_path(resume) if resume else None
    if not path:
        raise OutreachError("Attached resume file is missing", 400)

    # --- atomic claim: only one request can move approved -> sending
    claimed = OutreachCampaign.query.filter_by(id=camp.id, status="approved").update(
        {"status": "sending"}, synchronize_session=False)
    db.session.commit()
    if claimed != 1:
        raise OutreachError("This campaign is already being sent", 409)
    camp = db.session.get(OutreachCampaign, camp_id)

    try:
        msg = gmail_service.build_mime(
            account.email, camp.recruiter.email, camp.email_subject, camp.email_body,
            cc=gmail_service.parse_address_list(camp.cc), bcc=gmail_service.parse_address_list(camp.bcc),
            attachments=[path])
        token = _access_token(account)
        message_id, thread_id = gmail_service.send_message(token, msg)
    except (gmail_service.GmailError, crypto_service.CryptoError, OSError) as exc:
        camp.status, camp.error_message = "failed", str(exc)[:500]
        db.session.add(EmailActivity(campaign_id=camp.id, activity_type="failed", message=str(exc)[:500]))
        audit("outreach.send_failed", "campaign", camp.id, str(exc)[:300])
        db.session.commit()
        raise OutreachError(f"Send failed: {exc}", 502)

    camp.status, camp.sent_at, camp.error_message = "sent", _now(), None
    camp.gmail_message_id, camp.gmail_thread_id = message_id, thread_id
    db.session.add(EmailActivity(campaign_id=camp.id, activity_type="sent", subject=camp.email_subject,
                                 external_message_id=message_id))
    audit("outreach.sent", "campaign", camp.id, f"to={camp.recruiter.email} gmail_id={message_id}")
    db.session.commit()
    return camp


def retry_failed(camp):
    if camp.status != "failed":
        raise OutreachError("Only failed campaigns can be retried", 409)
    camp.status, camp.is_approved, camp.approved_at, camp.error_message = "draft", False, None, None
    audit("outreach.retry", "campaign", camp.id)
    db.session.commit()
    return camp


def cancel(camp):
    if camp.status in ("sent", "sending"):
        raise OutreachError("Sent emails cannot be cancelled", 409)
    camp.status, camp.is_approved = "cancelled", False
    audit("outreach.cancel", "campaign", camp.id)
    db.session.commit()
    return camp


def serialize(camp, full=False):
    d = {
        "id": camp.id, "candidate_id": camp.candidate_id, "candidate_name": camp.candidate.full_name,
        "job_id": camp.job_opportunity_id, "job_title": camp.job_opportunity.job_title,
        "company_name": camp.job_opportunity.company_name,
        "recruiter_name": camp.recruiter.full_name, "recruiter_email": camp.recruiter.email,
        "status": camp.status, "email_subject": camp.email_subject,
        "resume_id": camp.resume_id,
        "resume_name": camp.resume.original_filename if camp.resume else None,
        "sent_at": camp.sent_at.isoformat() if camp.sent_at else None,
        "error_message": camp.error_message,
    }
    if full:
        d.update({"email_body": camp.email_body, "cc": camp.cc, "bcc": camp.bcc,
                  "gmail_message_id": camp.gmail_message_id,
                  "activities": [{"type": a.activity_type, "at": a.occurred_at.isoformat(),
                                  "message": a.message}
                                 for a in sorted(camp.email_activities, key=lambda a: a.occurred_at)]})
    return d
