
from datetime import datetime, timezone

from app import db


class OutreachCampaign(db.Model):

    __tablename__ = "outreach_campaigns"

    id = db.Column(
        db.Integer,
        primary_key=True
    )

    # Who is this outreach for?
    candidate_id = db.Column(
        db.Integer,
        db.ForeignKey("candidates.id"),
        nullable=False,
        index=True
    )

    # Which job is being targeted?
    job_opportunity_id = db.Column(
        db.Integer,
        db.ForeignKey("job_opportunities.id"),
        nullable=False,
        index=True
    )

    # Who are we contacting?
    recruiter_id = db.Column(
        db.Integer,
        db.ForeignKey("recruiters.id"),
        nullable=False,
        index=True
    )

    # Resume attached to the email
    resume_id = db.Column(
        db.Integer,
        db.ForeignKey("resumes.id"),
        nullable=True
    )

    cc = db.Column(db.String(500), nullable=True)
    bcc = db.Column(db.String(500), nullable=True)

    # Gmail tracking
    gmail_message_id = db.Column(db.String(200), nullable=True, index=True)
    gmail_thread_id = db.Column(db.String(200), nullable=True)
    error_message = db.Column(db.Text, nullable=True)

    # Generated email content
    email_subject = db.Column(
        db.String(300),
        nullable=True
    )

    email_body = db.Column(
        db.Text,
        nullable=True
    )

    # Campaign workflow
    status = db.Column(
        db.String(50),
        default="draft",
        nullable=False,
        index=True
    )

    # Approval tracking
    is_approved = db.Column(
        db.Boolean,
        default=False,
        nullable=False
    )

    approved_at = db.Column(
        db.DateTime(timezone=True),
        nullable=True
    )

    # Sending tracking
    sent_at = db.Column(
        db.DateTime(timezone=True),
        nullable=True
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

    __table_args__ = (
        # One outreach per candidate per job per recruiter, ever.
        db.UniqueConstraint(
            "candidate_id", "job_opportunity_id", "recruiter_id",
            name="uq_campaign_candidate_job_recruiter"
        ),
    )

    # Relationships
    resume = db.relationship("Resume", foreign_keys=[resume_id])
    candidate = db.relationship("Candidate")
    job_opportunity = db.relationship("JobOpportunity")
    recruiter = db.relationship("Recruiter")

    def __repr__(self):
        return f"<OutreachCampaign {self.id}: {self.status}>"
