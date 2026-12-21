
from datetime import datetime, timezone

from app import db


class Resume(db.Model):

    __tablename__ = "resumes"

    id = db.Column(
        db.Integer,
        primary_key=True
    )

    # Resume owner
    candidate_id = db.Column(
        db.Integer,
        db.ForeignKey("candidates.id"),
        nullable=False,
        index=True
    )

    # File information
    original_filename = db.Column(
        db.String(255),
        nullable=False
    )

    stored_filename = db.Column(
        db.String(255),
        nullable=False,
        unique=True
    )

    file_path = db.Column(
        db.String(1000),
        nullable=False
    )

    file_type = db.Column(
        db.String(20),
        nullable=False
    )

    # Extracted resume content
    extracted_text = db.Column(
        db.Text,
        nullable=True
    )

    # Resume classification
    resume_type = db.Column(
        db.String(50),
        default="original",
        nullable=False
    )

    is_primary = db.Column(
        db.Boolean,
        default=False,
        nullable=False
    )

    # Customization provenance (only set for resume_type == "customized")
    parent_resume_id = db.Column(
        db.Integer,
        db.ForeignKey("resumes.id"),
        nullable=True
    )

    job_opportunity_id = db.Column(
        db.Integer,
        db.ForeignKey("job_opportunities.id"),
        nullable=True,
        index=True
    )

    # JSON report: what changed, what was rejected by the safety checks
    customization_report = db.Column(
        db.Text,
        nullable=True
    )

    pdf_path = db.Column(
        db.String(1000),
        nullable=True
    )

    # Timestamps
    uploaded_at = db.Column(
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

    # Relationship
    candidate = db.relationship(
        "Candidate",
        backref="resumes"
    )

    def __repr__(self):
        return f"<Resume {self.original_filename}>"
