from flask import Blueprint, jsonify, request

from app import db
from app.models import OutreachCampaign
from app.services import outreach_service as svc
from app.services.audit_service import audit

outreach_bp = Blueprint("outreach", __name__, url_prefix="/api/outreach")


def _get(camp_id):
    camp = db.session.get(OutreachCampaign, camp_id)
    if not camp:
        raise svc.OutreachError("Campaign not found", 404)
    return camp


def _wrap(fn):
    from functools import wraps

    @wraps(fn)
    def inner(*a, **k):
        try:
            return fn(*a, **k)
        except svc.OutreachError as exc:
            db.session.rollback()
            return jsonify({"error": str(exc)}), exc.status
    return inner


@outreach_bp.get("/")
@_wrap
def list_campaigns():
    q = OutreachCampaign.query.order_by(OutreachCampaign.id.desc())
    if request.args.get("status"):
        q = q.filter_by(status=request.args["status"])
    if request.args.get("candidate_id", type=int):
        q = q.filter_by(candidate_id=request.args["candidate_id"])
    return jsonify([svc.serialize(c) for c in q.limit(200).all()])


@outreach_bp.get("/<int:camp_id>")
@_wrap
def preview(camp_id):
    """Full preview: exactly what will be sent."""
    return jsonify(svc.serialize(_get(camp_id), full=True))


@outreach_bp.post("/")
@_wrap
def create():
    d = request.get_json(silent=True) or {}
    camp = svc.create_draft(d.get("candidate_id"), d.get("job_id"), d.get("resume_id"),
                            d.get("cc"), d.get("bcc"))
    return jsonify(svc.serialize(camp, full=True)), 201


@outreach_bp.put("/<int:camp_id>")
@_wrap
def edit(camp_id):
    return jsonify(svc.serialize(svc.update_draft(_get(camp_id), request.get_json(silent=True) or {}), full=True))


@outreach_bp.post("/<int:camp_id>/approve")
@_wrap
def approve(camp_id):
    return jsonify(svc.serialize(svc.approve(_get(camp_id)), full=True))


@outreach_bp.post("/<int:camp_id>/send")
@_wrap
def send(camp_id):
    return jsonify(svc.serialize(svc.send(camp_id), full=True))


@outreach_bp.post("/<int:camp_id>/retry")
@_wrap
def retry(camp_id):
    return jsonify(svc.serialize(svc.retry_failed(_get(camp_id)), full=True))


@outreach_bp.post("/<int:camp_id>/cancel")
@_wrap
def cancel(camp_id):
    return jsonify(svc.serialize(svc.cancel(_get(camp_id)), full=True))
