from datetime import datetime, timezone

from app import db


class JobOpportunity(db.Model):

    __tablename__ = "job_opportunities"

    id = db.Column(
        db.Integer,
        primary_key=True
    )

    # Job information
    job_title = db.Column(
        db.String(200),
        nullable=False,
        index=True
    )

    company_name = db.Column(
        db.String(200),
        nullable=True
    )

    job_description = db.Column(
        db.Text,
        nullable=True
    )

    required_skills = db.Column(
        db.Text,
        nullable=True
    )

    experience_required = db.Column(
        db.String(100),
        nullable=True
    )

    employment_type = db.Column(
        db.String(50),
        nullable=True
    )

    # Location information
    location = db.Column(
        db.String(200),
        nullable=True
    )

    work_mode = db.Column(
        db.String(50),
        nullable=True
    )

    # Opportunity source
    source_platform = db.Column(
        db.String(50),
        nullable=False
    )

    source_url = db.Column(
        db.String(1000),
        nullable=False,
        unique=True
    )

    # Filtering
    is_relevant = db.Column(
        db.Boolean,
        default=False,
        nullable=False
    )

    rejection_reason = db.Column(
        db.Text,
        nullable=True
    )

    # Recruiter relationship
    recruiter_id = db.Column(
        db.Integer,
        db.ForeignKey("recruiters.id"),
        nullable=True,
        index=True
    )

    recruiter = db.relationship(
        "Recruiter",
        backref="job_opportunities"
    )

    # Timestamps
    discovered_at = db.Column(
        db.DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False
    )

    created_at = db.Column(
        db.DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False
    )
    
    posted_at = db.Column(
    db.DateTime(timezone=True),
    nullable=True,
    index=True
    )


    def __repr__(self):
        return f"<JobOpportunity {self.job_title}>"