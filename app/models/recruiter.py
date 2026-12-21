from datetime import datetime, timezone

from app import db


class Recruiter(db.Model):

    __tablename__ = "recruiters"

    id = db.Column(
        db.Integer,
        primary_key=True
    )

    full_name = db.Column(
        db.String(120),
        nullable=False
    )

    email = db.Column(
        db.String(255),
        nullable=True,
        index=True
    )

    phone = db.Column(
        db.String(20),
        nullable=True
    )

    linkedin_url = db.Column(
        db.String(500),
        nullable=True
    )

    company_name = db.Column(
        db.String(200),
        nullable=True
    )

    job_title = db.Column(
        db.String(150),
        nullable=True
    )

    location = db.Column(
        db.String(150),
        nullable=True
    )

    is_verified = db.Column(
        db.Boolean,
        default=False,
        nullable=False
    )

    created_at = db.Column(
        db.DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False
    )

    updated_at = db.Column(
        db.DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False
    )

    def __repr__(self):
        return f"<Recruiter {self.full_name}>"