
import secrets
import requests

from flask import (
    Blueprint,
    current_app,
    redirect,
    request,
    session,
    jsonify,
    url_for
)

linkedin_bp = Blueprint(
    "linkedin",
    __name__,
    url_prefix="/auth/linkedin"
)

AUTHORIZATION_URL = (
    "https://www.linkedin.com/oauth/v2/authorization"
)

TOKEN_URL = (
    "https://www.linkedin.com/oauth/v2/accessToken"
)

USERINFO_URL = (
    "https://api.linkedin.com/v2/userinfo"
)


@linkedin_bp.get("/connect")
def connect():

    client_id = current_app.config["LINKEDIN_CLIENT_ID"]
    redirect_uri = current_app.config["LINKEDIN_REDIRECT_URI"]

    # Generate a unique CSRF-protection state for every login.
    state = secrets.token_urlsafe(32)

    session["linkedin_oauth_state"] = state

    params = {
        "response_type": "code",
        "client_id": client_id,
        "redirect_uri": redirect_uri,
        "scope": "openid profile email",
        "state": state
    }

    response = requests.Request(
        "GET",
        AUTHORIZATION_URL,
        params=params
    ).prepare()

    return redirect(response.url)


@linkedin_bp.get("/callback")
def callback():

    # Handle LinkedIn authorization errors.
    if request.args.get("error"):
        return jsonify({
            "error": "LinkedIn authorization denied",
            "details": request.args.get("error_description")
        }), 400

    # Validate state before exchanging the authorization code.
    returned_state = request.args.get("state")
    saved_state = session.pop("linkedin_oauth_state", None)

    if not saved_state or not returned_state:
        return jsonify({
            "error": "Missing OAuth state"
        }), 400

    if not secrets.compare_digest(saved_state, returned_state):
        return jsonify({
            "error": "Invalid OAuth state"
        }), 400

    code = request.args.get("code")

    if not code:
        return jsonify({
            "error": "Authorization code missing"
        }), 400

    # Exchange authorization code for an access token.
    token_data = {
        "grant_type": "authorization_code",
        "code": code,
        "redirect_uri": current_app.config[
            "LINKEDIN_REDIRECT_URI"
        ],
        "client_id": current_app.config[
            "LINKEDIN_CLIENT_ID"
        ],
        "client_secret": current_app.config[
            "LINKEDIN_CLIENT_SECRET"
        ]
    }

    try:
        token_response = requests.post(
            TOKEN_URL,
            data=token_data,
            headers={
                "Content-Type": "application/x-www-form-urlencoded"
            },
            timeout=20
        )

        if not token_response.ok:
            current_app.logger.error(
                "LinkedIn token exchange failed: HTTP %s",
                token_response.status_code
            )

            return jsonify({
                "error": "LinkedIn token exchange failed",
                "status": token_response.status_code
            }), 400

        token = token_response.json()
        access_token = token.get("access_token")

        if not access_token:
            return jsonify({
                "error": "Access token missing from response"
            }), 400

        # Retrieve the authenticated member's OIDC profile.
        profile_response = requests.get(
            USERINFO_URL,
            headers={
                "Authorization": f"Bearer {access_token}"
            },
            timeout=20
        )

        if not profile_response.ok:
            current_app.logger.error(
                "LinkedIn userinfo failed: HTTP %s",
                profile_response.status_code
            )

            return jsonify({
                "error": "Could not retrieve LinkedIn profile",
                "status": profile_response.status_code
            }), 400

        profile = profile_response.json()

        session["linkedin_profile"] = {
            "id": profile.get("sub"),
            "name": profile.get("name"),
            "email": profile.get("email"),
            "picture": profile.get("picture")
        }

        # Do not put the access token in the browser session.
        return redirect(url_for("linkedin.status"))

    except requests.RequestException:
        current_app.logger.exception(
            "LinkedIn network request failed"
        )

        return jsonify({
            "error": "Could not communicate with LinkedIn"
        }), 502


@linkedin_bp.get("/status")
def status():

    profile = session.get("linkedin_profile")

    return jsonify({
        "connected": bool(profile),
        "profile": profile
    })


@linkedin_bp.post("/disconnect")
def disconnect():

    session.pop("linkedin_profile", None)
    session.pop("linkedin_oauth_state", None)

    return jsonify({
        "connected": False
    })
