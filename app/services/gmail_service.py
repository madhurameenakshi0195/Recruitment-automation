"""Gmail OAuth + sending (send-only scope; the app never reads the inbox)."""

import base64
import mimetypes
import re
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
from pathlib import Path
from urllib.parse import urlencode

import requests

AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN_URL = "https://oauth2.googleapis.com/token"
USERINFO_URL = "https://openidconnect.googleapis.com/v1/userinfo"
SEND_URL = "https://gmail.googleapis.com/gmail/v1/users/me/messages/send"
SCOPES = "openid email https://www.googleapis.com/auth/gmail.send"

EMAIL_RE = re.compile(r"^[^@\s,;]+@[^@\s,;]+\.[A-Za-z]{2,}$")


class GmailError(Exception):
    pass


def parse_address_list(value):
    """'a@x.com, b@y.com' -> validated list. Raises on bad address (also blocks header injection)."""
    out = []
    for part in re.split(r"[,;]", value or ""):
        part = part.strip()
        if not part:
            continue
        if not EMAIL_RE.match(part):
            raise GmailError(f"Invalid email address: {part[:60]}")
        out.append(part)
    return out


def build_auth_url(client_id, redirect_uri, state):
    return AUTH_URL + "?" + urlencode({
        "client_id": client_id, "redirect_uri": redirect_uri, "response_type": "code",
        "scope": SCOPES, "state": state,
        "access_type": "offline", "prompt": "consent",  # ensures a refresh token
    })


def exchange_code(code, cfg):
    resp = requests.post(TOKEN_URL, data={
        "code": code, "client_id": cfg["GOOGLE_CLIENT_ID"], "client_secret": cfg["GOOGLE_CLIENT_SECRET"],
        "redirect_uri": cfg["GOOGLE_REDIRECT_URI"], "grant_type": "authorization_code",
    }, timeout=20)
    if not resp.ok:
        raise GmailError(f"Google token exchange failed (HTTP {resp.status_code})")
    return resp.json()


def fetch_email_address(access_token):
    resp = requests.get(USERINFO_URL, headers={"Authorization": f"Bearer {access_token}"}, timeout=20)
    if not resp.ok or not resp.json().get("email"):
        raise GmailError("Could not read the Gmail address")
    return resp.json()["email"]


def refresh_access_token(refresh_token, cfg):
    resp = requests.post(TOKEN_URL, data={
        "refresh_token": refresh_token, "client_id": cfg["GOOGLE_CLIENT_ID"],
        "client_secret": cfg["GOOGLE_CLIENT_SECRET"], "grant_type": "refresh_token",
    }, timeout=20)
    if not resp.ok:
        raise GmailError("Gmail authorization expired — reconnect Gmail")
    data = resp.json()
    expires = datetime.now(timezone.utc) + timedelta(seconds=int(data.get("expires_in", 3600)) - 60)
    return data["access_token"], expires


def build_mime(sender, to, subject, body, cc=None, bcc=None, attachments=None):
    for label, val in (("subject", subject), ("sender", sender), ("to", to)):
        if "\n" in val or "\r" in val:
            raise GmailError(f"Invalid characters in {label}")
    msg = EmailMessage()
    msg["From"] = sender
    msg["To"] = to
    if cc:
        msg["Cc"] = ", ".join(cc)
    if bcc:
        msg["Bcc"] = ", ".join(bcc)
    msg["Subject"] = subject
    msg.set_content(body)
    for path in attachments or []:
        p = Path(path)
        ctype, _ = mimetypes.guess_type(p.name)
        maintype, subtype = (ctype or "application/octet-stream").split("/", 1)
        msg.add_attachment(p.read_bytes(), maintype=maintype, subtype=subtype, filename=p.name)
    return msg


def send_message(access_token, msg):
    raw = base64.urlsafe_b64encode(msg.as_bytes()).decode()
    try:
        resp = requests.post(SEND_URL, headers={"Authorization": f"Bearer {access_token}"},
                             json={"raw": raw}, timeout=60)
    except requests.RequestException as exc:
        raise GmailError(f"Could not reach Gmail: {exc.__class__.__name__}")
    if not resp.ok:
        raise GmailError(f"Gmail rejected the message (HTTP {resp.status_code})")
    data = resp.json()
    return data.get("id"), data.get("threadId")
