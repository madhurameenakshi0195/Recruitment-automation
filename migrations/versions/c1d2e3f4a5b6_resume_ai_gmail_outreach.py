"""resume customization, gmail accounts, outreach send fields, audit log

Revision ID: c1d2e3f4a5b6
Revises: 936eae33e010
"""
from alembic import op
import sqlalchemy as sa

revision = "c1d2e3f4a5b6"
down_revision = "936eae33e010"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("candidates", sa.Column("skills", sa.Text(), nullable=True))
    op.add_column("candidates", sa.Column("target_roles", sa.Text(), nullable=True))

    with op.batch_alter_table("resumes") as b:
        b.add_column(sa.Column("parent_resume_id", sa.Integer(), nullable=True))
        b.add_column(sa.Column("job_opportunity_id", sa.Integer(), nullable=True))
        b.add_column(sa.Column("customization_report", sa.Text(), nullable=True))
        b.add_column(sa.Column("pdf_path", sa.String(1000), nullable=True))
        b.create_foreign_key("fk_resumes_parent", "resumes", ["parent_resume_id"], ["id"])
        b.create_foreign_key("fk_resumes_job", "job_opportunities", ["job_opportunity_id"], ["id"])
        b.create_index("ix_resumes_job_opportunity_id", ["job_opportunity_id"])

    with op.batch_alter_table("outreach_campaigns") as b:
        b.add_column(sa.Column("resume_id", sa.Integer(), nullable=True))
        b.add_column(sa.Column("cc", sa.String(500), nullable=True))
        b.add_column(sa.Column("bcc", sa.String(500), nullable=True))
        b.add_column(sa.Column("gmail_message_id", sa.String(200), nullable=True))
        b.add_column(sa.Column("gmail_thread_id", sa.String(200), nullable=True))
        b.add_column(sa.Column("error_message", sa.Text(), nullable=True))
        b.create_foreign_key("fk_campaign_resume", "resumes", ["resume_id"], ["id"])
        b.create_index("ix_outreach_campaigns_gmail_message_id", ["gmail_message_id"])
        b.create_unique_constraint(
            "uq_campaign_candidate_job_recruiter",
            ["candidate_id", "job_opportunity_id", "recruiter_id"],
        )

    op.create_table(
        "gmail_accounts",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("candidate_id", sa.Integer(), sa.ForeignKey("candidates.id"), nullable=False, unique=True),
        sa.Column("email", sa.String(255), nullable=False),
        sa.Column("refresh_token_enc", sa.Text(), nullable=False),
        sa.Column("access_token_enc", sa.Text(), nullable=True),
        sa.Column("access_token_expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("connected_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_gmail_accounts_candidate_id", "gmail_accounts", ["candidate_id"])

    op.create_table(
        "audit_logs",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("action", sa.String(80), nullable=False),
        sa.Column("entity_type", sa.String(50), nullable=True),
        sa.Column("entity_id", sa.Integer(), nullable=True),
        sa.Column("detail", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_audit_logs_action", "audit_logs", ["action"])
    op.create_index("ix_audit_logs_created_at", "audit_logs", ["created_at"])


def downgrade():
    op.drop_table("audit_logs")
    op.drop_table("gmail_accounts")
    with op.batch_alter_table("outreach_campaigns") as b:
        b.drop_constraint("uq_campaign_candidate_job_recruiter", type_="unique")
        b.drop_index("ix_outreach_campaigns_gmail_message_id")
        b.drop_constraint("fk_campaign_resume", type_="foreignkey")
        for c in ("error_message", "gmail_thread_id", "gmail_message_id", "bcc", "cc", "resume_id"):
            b.drop_column(c)
    with op.batch_alter_table("resumes") as b:
        b.drop_index("ix_resumes_job_opportunity_id")
        b.drop_constraint("fk_resumes_job", type_="foreignkey")
        b.drop_constraint("fk_resumes_parent", type_="foreignkey")
        for c in ("pdf_path", "customization_report", "job_opportunity_id", "parent_resume_id"):
            b.drop_column(c)
    op.drop_column("candidates", "target_roles")
    op.drop_column("candidates", "skills")
