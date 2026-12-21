
from datetime import datetime, timezone

from app import db


class EmailActivity(db.Model):

    __tablename__ = "email_activities"

    id = db.Column(
        db.Integer,
        primary_key=True
    )

    campaign_id = db.Column(
        db.Integer,
        db.ForeignKey("outreach_campaigns.id"),
        nullable=False,
        index=True
    )

    activity_type = db.Column(
        db.String(50),
        nullable=False
    )

    subject = db.Column(
        db.String(300),
        nullable=True
    )

    message = db.Column(
        db.Text,
        nullable=True
    )

    external_message_id = db.Column(
        db.String(500),
        nullable=True,
        index=True
    )

    occurred_at = db.Column(
        db.DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False
    )

    campaign = db.relationship(
        "OutreachCampaign",
        backref="email_activities"
    )

    def __repr__(self):
        return f"<EmailActivity {self.activity_type}>"
