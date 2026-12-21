"""Pipeline analytics + exportable dark-themed HTML report.
Reply / follow-up metrics are intentionally absent (modules 6 and 8 are deferred)."""

import html
from datetime import datetime, timezone

from sqlalchemy import func

from app import db
from app.models import Candidate, JobOpportunity, OutreachCampaign, Recruiter


def summary(candidate_id=None):
    jobs_q = db.session.query(func.count(JobOpportunity.id))
    total_jobs = jobs_q.scalar() or 0
    relevant = jobs_q.filter(JobOpportunity.is_relevant.is_(True)).scalar() or 0

    camp = db.session.query(OutreachCampaign.status, func.count(OutreachCampaign.id))
    if candidate_id:
        camp = camp.filter(OutreachCampaign.candidate_id == candidate_id)
    by_status = dict(camp.group_by(OutreachCampaign.status).all())

    sent = by_status.get("sent", 0)
    failed = by_status.get("failed", 0)
    attempted = sent + failed

    rq = (db.session.query(func.count(func.distinct(OutreachCampaign.recruiter_id)))
          .filter(OutreachCampaign.status == "sent"))
    if candidate_id:
        rq = rq.filter(OutreachCampaign.candidate_id == candidate_id)

    return {
        "candidates": db.session.query(func.count(Candidate.id)).scalar() or 0,
        "recruiters_in_database": db.session.query(func.count(Recruiter.id)).scalar() or 0,
        "opportunities_discovered": total_jobs,
        "relevant_jobs": relevant,
        "rejected_jobs": total_jobs - relevant,
        "campaigns_total": sum(by_status.values()),
        "campaigns_by_status": by_status,
        "recruiters_contacted": rq.scalar() or 0,
        "emails_sent": sent,
        "emails_failed": failed,
        "send_success_rate": round(100 * sent / attempted, 1) if attempted else None,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "note": "Replies and follow-ups are not tracked yet (deferred modules).",
    }


def render_report_html(s):
    e = html.escape
    def card(label, value):
        return f'<div class="c"><p>{e(label)}</p><h2>{e(str(value))}</h2></div>'
    rate = "n/a" if s["send_success_rate"] is None else f'{s["send_success_rate"]}%'
    status_rows = "".join(
        f"<tr><td>{e(k)}</td><td>{v}</td></tr>" for k, v in sorted(s["campaigns_by_status"].items())
    ) or '<tr><td colspan="2">No campaigns yet</td></tr>'
    return f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><title>RecruitAI Report</title>
<style>body{{background:#111;color:#f5f5f5;font-family:-apple-system,Segoe UI,sans-serif;margin:0;padding:40px}}
h1{{margin:0 0 4px}}.m{{color:#999}}.g{{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:16px;margin:28px 0}}
.c{{background:#1d1d1d;border:1px solid #303030;border-radius:12px;padding:18px}}.c p{{color:#999;margin:0 0 6px;font-size:13px}}
.c h2{{margin:0;color:#ed8b45}}table{{border-collapse:collapse;width:100%;max-width:420px;background:#1d1d1d}}
td,th{{border:1px solid #303030;padding:8px 12px;text-align:left}}</style></head><body>
<h1>RecruitAI Outreach Report</h1><p class="m">Generated {e(s["generated_at"])}</p>
<div class="g">{card("Opportunities discovered", s["opportunities_discovered"])}{card("Relevant jobs", s["relevant_jobs"])}
{card("Rejected jobs", s["rejected_jobs"])}{card("Recruiters contacted", s["recruiters_contacted"])}
{card("Emails sent", s["emails_sent"])}{card("Emails failed", s["emails_failed"])}{card("Send success rate", rate)}</div>
<h3>Campaigns by status</h3><table><tr><th>Status</th><th>Count</th></tr>{status_rows}</table>
<p class="m">{e(s["note"])}</p></body></html>"""
