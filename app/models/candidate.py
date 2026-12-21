from datetime import datetime, timezone

from app import db


class Candidate(db.Model):

    __tablename__ = "candidates"

    # Primary key
    id = db.Column(
        db.Integer,
        primary_key=True
    )

    # Personal information
    full_name = db.Column(
        db.String(120),
        nullable=False
    )

    email = db.Column(
        db.String(255),
        unique=True,
        nullable=False,
        index=True
    )

    phone = db.Column(
        db.String(20),
        nullable=True
    )

    location = db.Column(
        db.String(150),
        nullable=True
    )

    # Professional information
    experience_years = db.Column(
        db.Numeric(4, 1),
        nullable=True
    )

    professional_summary = db.Column(
        db.Text,
        nullable=True
    )

    # Comma separated lists (e.g. "Java, Spring Boot, AWS")
    skills = db.Column(
        db.Text,
        nullable=True
    )

    target_roles = db.Column(
        db.Text,
        nullable=True
    )

    # Account status
    is_active = db.Column(
        db.Boolean,
        default=True,
        nullable=False
    )

    # Timestamps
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
        return f"<Candidate {self.full_name}>"