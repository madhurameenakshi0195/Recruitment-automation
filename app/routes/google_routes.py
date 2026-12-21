import secrets
from datetime import datetime, timezone

from flask import Blueprint, current_app, jsonify, redirect, request, session

from app import db
from app.models import Candidate, GmailAccount
from app.services import crypto_service, gmail_service
from app.services.audit_service import audit

google_bp = Blueprint("google", __name__, url_prefix="/auth/google")


@google_bp.get("/connect/<int:candidate_id>")
def connect(candidate_id):
    cfg = current_app.config
    if not cfg.get("GOOGLE_CLIENT_ID") or not cfg.get("GOOGLE_CLIENT_SECRET"):
        return jsonify({"error": "GOOGLE_CLIENT_ID / GOOGLE_CLIENT_SECRET not configured"}), 500
    if not db.session.get(Candidate, candidate_id):
        return jsonify({"error": "Candidate not found"}), 404
    state = secrets.token_urlsafe(32)
    session["google_oauth_state"] = state
    session["google_oauth_candidate"] = candidate_id
    return redirect(gmail_service.build_auth_url(cfg["GOOGLE_CLIENT_ID"], cfg["GOOGLE_REDIRECT_URI"], state))


@google_bp.get("/callback")
def callback():
    saved = session.pop("google_oauth_state", None)
    candidate_id = session.pop("google_oauth_candidate", None)
    returned = request.args.get("state")

    if request.args.get("error"):
        return jsonify({"error": "Google authorization denied"}), 400
    if not saved or not returned or not secrets.compare_digest(saved, returned) or not candidate_id:
        return jsonify({"error": "Invalid OAuth state"}), 400
    code = request.args.get("code")
    if not code:
        return jsonify({"error": "Authorization code missing"}), 400

    cfg = current_app.config
    try:
        tokens = gmail_service.exchange_code(code, cfg)
        refresh = tokens.get("refresh_token")
        if not refresh:
            return jsonify({"error": "Google did not return a refresh token. Remove the app at "
                                     "myaccount.google.com/permissions and connect again."}), 400
        address = gmail_service.fetch_email_address(tokens["access_token"])
        key = cfg["TOKEN_ENCRYPTION_KEY"]
        account = GmailAccount.query.filter_by(candidate_id=candidate_id).first() or \
            GmailAccount(candidate_id=candidate_id)
        account.email = address
        account.refresh_token_enc = crypto_service.encrypt(refresh, key)
        account.access_token_enc = crypto_service.encrypt(tokens["access_token"], key)
        account.access_token_expires_at = None  # forces refresh on first send
        account.connected_at = datetime.now(timezone.utc)
        db.session.add(account)
        audit("gmail.connect", "candidate", candidate_id, address)
        db.session.commit()
    except (gmail_service.GmailError, crypto_service.CryptoError) as exc:
        return jsonify({"error": str(exc)}), 400

    return redirect("/candidates?gmail=connected")


@google_bp.post("/disconnect/<int:candidate_id>")
def disconnect(candidate_id):
    account = GmailAccount.query.filter_by(candidate_id=candidate_id).first()
    if account:
        db.session.delete(account)
        audit("gmail.disconnect", "candidate", candidate_id)
        db.session.commit()
    return jsonify({"connected": False})
