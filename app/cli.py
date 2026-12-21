"""Command-line pipeline runner.

    flask pipeline-run            # draft outreach for every active candidate x relevant job
    flask pipeline-run --candidate 3 --limit 10

It only creates DRAFTS. Nothing is ever sent without a human approving it in the UI,
so this is safe to schedule with cron / Task Scheduler.
"""

import click

from app import db
from app.models import Candidate, JobOpportunity, OutreachCampaign
from app.services import outreach_service as svc


def register_cli(app):

    @app.cli.command("pipeline-run")
    @click.option("--candidate", "candidate_id", type=int, default=None)
    @click.option("--limit", type=int, default=20, help="Max drafts per candidate per run")
    def pipeline_run(candidate_id, limit):
        q = Candidate.query.filter_by(is_active=True)
        if candidate_id:
            q = q.filter_by(id=candidate_id)

        created = skipped = 0
        for cand in q.all():
            roles = [r.strip().lower() for r in (cand.target_roles or "").split(",") if r.strip()]
            jobs = (JobOpportunity.query.filter(JobOpportunity.is_relevant.is_(True),
                                                JobOpportunity.recruiter_id.isnot(None))
                    .order_by(JobOpportunity.discovered_at.desc()).limit(500).all())
            made = 0
            for job in jobs:
                if made >= limit:
                    break
                if roles and not any(r in job.job_title.lower() for r in roles):
                    continue
                if OutreachCampaign.query.filter_by(candidate_id=cand.id, job_opportunity_id=job.id).first():
                    continue
                try:
                    svc.create_draft(cand.id, job.id)
                    made += 1
                    created += 1
                except svc.OutreachError as exc:
                    db.session.rollback()
                    skipped += 1
                    app.logger.info("pipeline skip cand=%s job=%s: %s", cand.id, job.id, exc)
        click.echo(f"Drafts created: {created}  skipped: {skipped}  (review & approve them in the Outreach page)")
