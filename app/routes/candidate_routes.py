
from flask import Blueprint, request, jsonify

from app import db
from app.models import Candidate

candidate_bp = Blueprint(
    "candidates",
    __name__,
    url_prefix="/api/candidates"
)


def serialize_candidate(candidate):
    return {
        "id": candidate.id,
        "full_name": candidate.full_name,
        "email": candidate.email,
        "phone": candidate.phone,
        "location": candidate.location,
        "experience_years": (
            float(candidate.experience_years)
            if candidate.experience_years is not None else None
        ),
        "professional_summary": candidate.professional_summary,
        "skills": candidate.skills,
        "target_roles": candidate.target_roles,
        "is_active": candidate.is_active,
        "gmail_connected": bool(candidate.gmail_account),
        "gmail_email": candidate.gmail_account.email if candidate.gmail_account else None,
    }


# GET: Fetch all candidates
@candidate_bp.get("/")
def get_candidates():

    candidates = Candidate.query.order_by(
        Candidate.created_at.desc()
    ).all()

    return jsonify([serialize_candidate(c) for c in candidates]), 200


# GET: Fetch one candidate
@candidate_bp.get("/<int:candidate_id>")
def get_candidate(candidate_id):

    candidate = db.session.get(Candidate, candidate_id)

    if candidate is None:
        return jsonify({
            "error": "Candidate not found"
        }), 404

    return jsonify(serialize_candidate(candidate)), 200


# POST: Create a candidate
@candidate_bp.post("/")
def create_candidate():

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({
            "error": "Request body must be a JSON object"
        }), 400

    full_name = data.get("full_name")
    email = data.get("email")

    if not isinstance(full_name, str) or not full_name.strip():
        return jsonify({
            "error": "Full name is required"
        }), 400

    if not isinstance(email, str) or not email.strip():
        return jsonify({
            "error": "Email is required"
        }), 400

    email = email.strip().lower()

    existing_candidate = Candidate.query.filter_by(
        email=email
    ).first()

    if existing_candidate:
        return jsonify({
            "error": "A candidate with this email already exists"
        }), 409

    candidate = Candidate(
        full_name=full_name.strip(),
        email=email,
        phone=data.get("phone"),
        location=data.get("location"),
        professional_summary=data.get("professional_summary"),
        experience_years=data.get("experience_years"),
        skills=data.get("skills"),
        target_roles=data.get("target_roles"),
    )

    try:
        db.session.add(candidate)
        db.session.commit()

    except Exception:
        db.session.rollback()

        return jsonify({
            "error": "Could not create candidate"
        }), 500

    return jsonify({
        "message": "Candidate created successfully",
        "candidate_id": candidate.id
    }), 201


# PUT: Update a candidate
@candidate_bp.put("/<int:candidate_id>")
def update_candidate(candidate_id):

    candidate = db.session.get(Candidate, candidate_id)

    if candidate is None:
        return jsonify({"error": "Candidate not found"}), 404

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({"error": "Request body must be a JSON object"}), 400

    for field in ("full_name", "phone", "location", "professional_summary",
                  "skills", "target_roles", "experience_years"):
        if field in data:
            setattr(candidate, field, data[field])

    if "email" in data:
        email = (data["email"] or "").strip().lower()
        clash = Candidate.query.filter(
            Candidate.email == email, Candidate.id != candidate.id
        ).first()
        if not email or clash:
            return jsonify({"error": "Valid, unused email required"}), 409
        candidate.email = email

    try:
        db.session.commit()
    except Exception:
        db.session.rollback()
        return jsonify({"error": "Could not update candidate"}), 500

    return jsonify(serialize_candidate(candidate)), 200


# DELETE: Deactivate (soft delete keeps send history intact)
@candidate_bp.delete("/<int:candidate_id>")
def deactivate_candidate(candidate_id):

    candidate = db.session.get(Candidate, candidate_id)

    if candidate is None:
        return jsonify({"error": "Candidate not found"}), 404

    candidate.is_active = False
    db.session.commit()

    return jsonify({"message": "Candidate deactivated"}), 200
