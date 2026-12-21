
from datetime import datetime, timezone
from urllib.parse import urlparse

import requests
from flask import Blueprint, request, jsonify, current_app
from sqlalchemy.exc import IntegrityError
from app.models.recruiter import Recruiter

from app import db
from app.models import JobOpportunity
from app.services.job_discovery_service import (
    filter_job,
    extract_emails,
    parse_datetime,
)
from app.services.job_import_service import import_job_items

job_bp = Blueprint("jobs", __name__, url_prefix="/api/jobs")


def valid_url(value):
    if not value:
        return False

    parsed = urlparse(value.strip())

    return parsed.scheme in ("http", "https") and bool(parsed.netloc)


def serialize_job(job):
    return {
        "id": job.id,
        "job_title": job.job_title,
        "company_name": job.company_name,
        "location": job.location,
        "employment_type": job.employment_type,
        "work_mode": job.work_mode,
        "source_platform": job.source_platform,
        "source_url": job.source_url,
        "posted_at": (
            job.posted_at.isoformat()
            if job.posted_at else None
        ),
        "is_relevant": job.is_relevant,
        "rejection_reason": job.rejection_reason,
    }


@job_bp.get("/")
def get_jobs():
    jobs = JobOpportunity.query.order_by(
        JobOpportunity.discovered_at.desc()
    ).all()

    return jsonify([serialize_job(job) for job in jobs])


@job_bp.post("/")
def create_job():
    data = request.get_json(silent=True) or {}

    required = [
        "job_title",
        "job_description",
        "location",
        "source_url",
    ]

    if any(not str(data.get(field, "")).strip() for field in required):
        return jsonify({
            "error": "Job title, description, location and source URL are required"
        }), 400

    source_url = data["source_url"].strip()

    if not valid_url(source_url):
        return jsonify({"error": "A valid HTTP or HTTPS source URL is required"}), 400

    posted_at = parse_datetime(data.get("posted_at"))

    relevant, reason = filter_job(
        title=data["job_title"],
        description=data["job_description"],
        location=data["location"],
        employment_type=data.get("employment_type"),
    )

    job = JobOpportunity(
        job_title=data["job_title"].strip(),
        company_name=(data.get("company_name") or "").strip(),
        job_description=data["job_description"].strip(),
        required_skills=data.get("required_skills", ""),
        experience_required=data.get("experience_required", ""),
        employment_type=data.get("employment_type", "Unknown"),
        location=data["location"].strip(),
        work_mode=data.get("work_mode", "Unknown"),
        source_platform=data.get("source_platform", "Manual"),
        source_url=source_url,
        posted_at=posted_at,
        is_relevant=relevant,
        rejection_reason=reason,
    )

    try:
        db.session.add(job)
        db.session.commit()

    except IntegrityError:
        db.session.rollback()
        return jsonify({"error": "This job URL already exists"}), 409

    except Exception:
        db.session.rollback()
        return jsonify({"error": "Could not save job"}), 500

    return jsonify({
        "message": "Job saved",
        "id": job.id,
        "is_relevant": relevant,
        "rejection_reason": reason,
        "recruiter_emails": extract_emails(
            data["job_description"]
        ),
    }), 201


@job_bp.post("/import")
def import_jobs():
    data = request.get_json(silent=True) or {}
    incoming_jobs = data.get("jobs", [])

    if not isinstance(incoming_jobs, list) or not incoming_jobs:
        return jsonify({
            "error": "Provide a non-empty jobs array"
        }), 400

    try:
        result = import_job_items(incoming_jobs)
    except IntegrityError:
        db.session.rollback()
        return jsonify({
            "error": "Database conflict during import. Please retry."
        }), 409
    except Exception:
        db.session.rollback()
        current_app.logger.exception("Job import failed")
        return jsonify({"error": "Could not import jobs"}), 500

    return jsonify({
        "message": "Job import completed",
        "inserted_count": len(result["inserted"]),
        "rejected_count": len(result["rejected"]),
        **result,
    }), 201


@job_bp.post("/discover/paste")
def discover_from_paste():
    """Import a post the user copied from a source they are allowed to use
    (e.g. a LinkedIn post they can see). No scraping: the text comes from the user."""
    data = request.get_json(silent=True) or {}
    item = {
        "job_title": data.get("job_title"),
        "job_description": data.get("post_text") or data.get("job_description"),
        "location": data.get("location"),
        "source_url": data.get("source_url"),
        "company_name": data.get("company_name"),
        "employment_type": data.get("employment_type") or "C2C",
        "source_platform": data.get("source_platform") or "LinkedIn (manual paste)",
        "posted_at": data.get("posted_at") or datetime.now(timezone.utc).isoformat(),
    }
    try:
        result = import_job_items([item], require_recent=data.get("require_recent", True))
        status = 201 if result["inserted"] else 200
        return jsonify(result), status
    except IntegrityError:
        db.session.rollback()
        return jsonify({"error": "Job already exists"}), 409


@job_bp.post("/discover/feeds")
def discover_from_feeds():
    """Pull jobs from JSON feeds you configured in DISCOVERY_FEED_URLS (sources you are authorized to use).
    Each feed must return {"jobs": [ ...same fields as /import... ]}."""
    urls = current_app.config.get("DISCOVERY_FEED_URLS") or []
    if not urls:
        return jsonify({"error": "No DISCOVERY_FEED_URLS configured"}), 400

    role = ((request.get_json(silent=True) or {}).get("role") or "").strip().lower()
    collected, errors = [], []
    for url in urls:
        try:
            resp = requests.get(url, timeout=20)
            resp.raise_for_status()
            items = resp.json().get("jobs", [])
            collected.extend(i for i in items if isinstance(i, dict) and
                             (not role or role in (i.get("job_title") or "").lower()))
        except (requests.RequestException, ValueError, AttributeError):
            errors.append(url)

    if not collected:
        return jsonify({"inserted": [], "rejected": [], "feed_errors": errors}), 200
    try:
        result = import_job_items(collected)
    except IntegrityError:
        db.session.rollback()
        return jsonify({"error": "Database conflict during import"}), 409
    result["feed_errors"] = errors
    return jsonify(result), 201
