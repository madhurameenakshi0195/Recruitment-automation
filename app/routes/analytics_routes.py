from flask import Blueprint, Response, jsonify, request

from app.services import analytics_service

analytics_bp = Blueprint("analytics", __name__)


@analytics_bp.get("/api/analytics/summary")
def summary():
    return jsonify(analytics_service.summary(request.args.get("candidate_id", type=int)))


@analytics_bp.get("/analytics/report.html")
def report():
    html = analytics_service.render_report_html(analytics_service.summary(request.args.get("candidate_id", type=int)))
    return Response(html, mimetype="text/html",
                    headers={"Content-Disposition": "attachment; filename=recruitai-report.html"})
