
from flask import Blueprint, request, jsonify
from sqlalchemy import func
from app import db
from app.models.recruiter import Recruiter

recruiter_bp = Blueprint(
    "recruiters",
    __name__,
    url_prefix="/api/recruiters"
)


def serialize_recruiter(recruiter):
    return {
        "id": recruiter.id,
        "full_name": recruiter.full_name,
        "email": recruiter.email,
        "phone": recruiter.phone,
        "linkedin_url": recruiter.linkedin_url,
        "company_name": recruiter.company_name,
        "job_title": recruiter.job_title,
        "location": recruiter.location,
        "is_verified": recruiter.is_verified,
        "created_at": recruiter.created_at.isoformat(),
    }


@recruiter_bp.get("/")
def get_recruiters():
    recruiters = Recruiter.query.order_by(
        Recruiter.created_at.desc()
    ).all()

    return jsonify([
        serialize_recruiter(recruiter)
        for recruiter in recruiters
    ])


@recruiter_bp.get("/<int:recruiter_id>")
def get_recruiter(recruiter_id):
    recruiter = db.session.get(Recruiter, recruiter_id)

    if not recruiter:
        return jsonify({"error": "Recruiter not found"}), 404

    return jsonify(serialize_recruiter(recruiter))


@recruiter_bp.post("/")
def create_recruiter():
    data = request.get_json(silent=True) or {}

    full_name = (data.get("full_name") or "").strip()
    email = (data.get("email") or "").strip().lower()

    if not full_name:
        return jsonify({"error": "Recruiter name is required"}), 400

    if email:
        existing = Recruiter.query.filter(
            func.lower(Recruiter.email) == email
        ).first()

        if existing:
            return jsonify({
                "error": "Recruiter email already exists"
            }), 409

    recruiter = Recruiter(
        full_name=full_name,
        email=email or None,
        phone=data.get("phone"),
        linkedin_url=data.get("linkedin_url"),
        company_name=data.get("company_name"),
        job_title=data.get("job_title"),
        location=data.get("location"),
        is_verified=False,
    )

    db.session.add(recruiter)
    db.session.commit()

    return jsonify({
        "message": "Recruiter created successfully",
        "recruiter": serialize_recruiter(recruiter)
    }), 201
