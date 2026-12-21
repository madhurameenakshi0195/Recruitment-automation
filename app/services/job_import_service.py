"""Shared job import logic (used by /import, paste discovery and feed discovery)."""

from urllib.parse import urlparse

from app import db
from app.models import JobOpportunity
from app.models.recruiter import Recruiter
from app.services.job_discovery_service import extract_emails, filter_job, parse_datetime


def valid_url(value):
    if not value:
        return False
    parsed = urlparse(value.strip())
    return parsed.scheme in ("http", "https") and bool(parsed.netloc)


def import_job_items(incoming_jobs, require_recent=True):
    """Filter + store jobs and their recruiter. Caller handles IntegrityError."""
    inserted, rejected, seen_urls = [], [], set()

    for item in incoming_jobs:
        if not isinstance(item, dict):
            rejected.append({"reason": "Invalid job record"})
            continue

        title = (item.get("job_title") or "").strip()
        description = (item.get("job_description") or "").strip()
        location = (item.get("location") or "").strip()
        source_url = (item.get("source_url") or "").strip()
        posted_at = parse_datetime(item.get("posted_at"))

        if not title or not description or not location:
            rejected.append({"job_title": title, "reason": "Missing title, description or location"})
            continue
        if not valid_url(source_url):
            rejected.append({"job_title": title, "reason": "Valid source URL required"})
            continue
        if source_url in seen_urls:
            rejected.append({"job_title": title, "reason": "Duplicate URL in import batch"})
            continue
        seen_urls.add(source_url)

        relevant, reason = filter_job(
            title=title, description=description, location=location,
            employment_type=item.get("employment_type"),
            posted_at=posted_at, require_recent=require_recent,
        )
        if not relevant:
            rejected.append({"job_title": title, "source_url": source_url, "reason": reason})
            continue

        if JobOpportunity.query.filter_by(source_url=source_url).first():
            rejected.append({"job_title": title, "source_url": source_url, "reason": "Job already exists"})
            continue

        recruiter_emails = extract_emails(description)
        recruiter = None
        if recruiter_emails:
            email = recruiter_emails[0].strip().lower()
            recruiter = Recruiter.query.filter(db.func.lower(Recruiter.email) == email).first()
            if not recruiter:
                recruiter = Recruiter(
                    full_name=(item.get("recruiter_name") or "Unknown Recruiter").strip()[:120],
                    email=email,
                    company_name=(item.get("company_name") or "").strip() or None,
                    job_title=title[:150], location=location[:150], is_verified=False,
                )
                db.session.add(recruiter)
                db.session.flush()

        db.session.add(JobOpportunity(
            job_title=title, company_name=(item.get("company_name") or "").strip(),
            job_description=description, required_skills=item.get("required_skills", ""),
            experience_required=item.get("experience_required", ""),
            employment_type=item.get("employment_type", "C2C"), location=location,
            work_mode=item.get("work_mode", "Unknown"),
            source_platform=item.get("source_platform", "Authorized source"),
            source_url=source_url, posted_at=posted_at,
            recruiter_id=recruiter.id if recruiter else None,
            is_relevant=True, rejection_reason=None,
        ))
        inserted.append({"job_title": title, "source_url": source_url,
                         "recruiter_email": recruiter.email if recruiter else None,
                         "all_extracted_emails": recruiter_emails})

    db.session.commit()
    return {"inserted": inserted, "rejected": rejected}
