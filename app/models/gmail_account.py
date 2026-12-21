from datetime import datetime, timezone

from app import db


class GmailAccount(db.Model):
    """A candidate's connected Gmail account. Tokens are stored encrypted."""

    __tablename__ = "gmail_accounts"

    id = db.Column(db.Integer, primary_key=True)

    candidate_id = db.Column(
        db.Integer,
        db.ForeignKey("candidates.id"),
        nullable=False,
        unique=True,
        index=True
    )

    email = db.Column(db.String(255), nullable=False)

    # Fernet-encrypted values (never store plaintext tokens)
    refresh_token_enc = db.Column(db.Text, nullable=False)
    access_token_enc = db.Column(db.Text, nullable=True)
    access_token_expires_at = db.Column(db.DateTime(timezone=True), nullable=True)

    connected_at = db.Column(
        db.DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False
    )

    candidate = db.relationship("Candidate", backref=db.backref("gmail_account", uselist=False))
