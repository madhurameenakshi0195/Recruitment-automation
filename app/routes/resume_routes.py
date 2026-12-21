import json
from pathlib import Path

from flask import Blueprint, current_app, jsonify, request, send_file

from app import db
from app.models import Candidate, JobOpportunity, Resume
from app.services import ai_service, docx_service, resume_service
from app.services.audit_service import audit

resume_bp = Blueprint("resumes", __name__, url_prefix="/api")


def serialize_resume(r):
    return {
        "id": r.id, "candidate_id": r.candidate_id, "original_filename": r.original_filename,
        "file_type": r.file_type, "resume_type": r.resume_type, "is_primary": r.is_primary,
        "job_opportunity_id": r.job_opportunity_id, "has_pdf": bool(r.pdf_path),
        "uploaded_at": r.uploaded_at.isoformat(),
        "text_chars": len(r.extracted_text or ""),
    }


@resume_bp.get("/candidates/<int:candidate_id>/resumes")
def list_resumes(candidate_id):
    rows = Resume.query.filter_by(candidate_id=candidate_id).order_by(Resume.id.desc()).all()
    return jsonify([serialize_resume(r) for r in rows])


@resume_bp.post("/candidates/<int:candidate_id>/resumes")
def upload_resume(candidate_id):
    candidate = db.session.get(Candidate, candidate_id)
    if not candidate:
        return jsonify({"error": "Candidate not found"}), 404

    file = request.files.get("resume")
    if not file or not file.filename:
        return jsonify({"error": "Attach a file in the 'resume' field"}), 400

    cfg = current_app.config
    try:
        ext = resume_service.validate_upload(
            file.filename, file.stream.read(8), cfg["ALLOWED_RESUME_EXTENSIONS"])
        file.stream.seek(0)
        stored = resume_service.new_stored_name(ext)
        path = Path(cfg["UPLOAD_FOLDER"]) / stored
        file.save(path)
        try:
            text = resume_service.extract_text(path, ext)
        except resume_service.ResumeError:
            path.unlink(missing_ok=True)
            raise
    except resume_service.ResumeError as exc:
        return jsonify({"error": str(exc)}), 400

    first = Resume.query.filter_by(candidate_id=candidate_id, resume_type="original").count() == 0
    resume = Resume(candidate_id=candidate_id, original_filename=Path(file.filename).name[:255],
                    stored_filename=stored, file_path=str(path), file_type=ext,
                    extracted_text=text, resume_type="original", is_primary=first)
    db.session.add(resume)
    audit("resume.upload", "candidate", candidate_id, f"{resume.original_filename} ({ext})")
    db.session.commit()
    return jsonify(serialize_resume(resume)), 201


@resume_bp.post("/resumes/<int:resume_id>/primary")
def set_primary(resume_id):
    resume = db.session.get(Resume, resume_id)
    if not resume or resume.resume_type != "original":
        return jsonify({"error": "Only uploaded (original) resumes can be primary"}), 404
    Resume.query.filter_by(candidate_id=resume.candidate_id).update({"is_primary": False})
    resume.is_primary = True
    db.session.commit()
    return jsonify(serialize_resume(resume))


@resume_bp.get("/resumes/<int:resume_id>/download")
def download_resume(resume_id):
    resume = db.session.get(Resume, resume_id)
    if not resume:
        return jsonify({"error": "Resume not found"}), 404
    want_pdf = request.args.get("format") == "pdf" and resume.pdf_path
    path = resume.pdf_path if want_pdf else resume.file_path
    if not Path(path).exists():
        return jsonify({"error": "File missing on disk"}), 404
    return send_file(path, as_attachment=True,
                     download_name=Path(path).name if resume.resume_type == "customized" else resume.original_filename)


@resume_bp.get("/resumes/<int:resume_id>/report")
def customization_report(resume_id):
    resume = db.session.get(Resume, resume_id)
    if not resume or not resume.customization_report:
        return jsonify({"error": "No report for this resume"}), 404
    return jsonify(json.loads(resume.customization_report))


@resume_bp.delete("/resumes/<int:resume_id>")
def delete_resume(resume_id):
    from app.models import OutreachCampaign
    resume = db.session.get(Resume, resume_id)
    if not resume:
        return jsonify({"error": "Resume not found"}), 404
    if OutreachCampaign.query.filter_by(resume_id=resume_id).first():
        return jsonify({"error": "Resume is used by an outreach campaign and cannot be deleted"}), 409
    for p in (resume.file_path, resume.pdf_path):
        if p:
            Path(p).unlink(missing_ok=True)
    db.session.delete(resume)
    audit("resume.delete", "resume", resume_id)
    db.session.commit()
    return jsonify({"message": "Deleted"})


@resume_bp.post("/resumes/customize")
def customize():
    """Create a job-specific copy of a resume. The original is never modified."""
    data = request.get_json(silent=True) or {}
    candidate = db.session.get(Candidate, data.get("candidate_id") or 0)
    job = db.session.get(JobOpportunity, data.get("job_id") or 0)
    if not candidate or not job:
        return jsonify({"error": "Candidate or job not found"}), 404

    if data.get("resume_id"):
        source = db.session.get(Resume, data["resume_id"])
    else:
        source = (Resume.query.filter_by(candidate_id=candidate.id, is_primary=True).first()
                  or Resume.query.filter_by(candidate_id=candidate.id, resume_type="original")
                  .order_by(Resume.id.desc()).first())
    if not source or source.candidate_id != candidate.id or source.resume_type != "original":
        return jsonify({"error": "Upload an original resume for this candidate first"}), 400

    cfg = current_app.config
    try:
        clean, rejected = ai_service.customize_resume(
            source.extracted_text, job, cfg.get("GEMINI_API_KEY"), cfg.get("GEMINI_MODEL"))
    except ai_service.AIError as exc:
        audit("resume.customize_failed", "candidate", candidate.id, str(exc))
        db.session.commit()
        return jsonify({"error": str(exc)}), 502

    out_dir = Path(cfg["GENERATED_FOLDER"])
    out_dir.mkdir(parents=True, exist_ok=True)
    safe = "".join(c if c.isalnum() else "_" for c in candidate.full_name)[:40]
    stored = resume_service.new_stored_name("docx")
    out_path = out_dir / stored
    if source.file_type == "docx":
        applied = docx_service.apply_to_docx(source.file_path, out_path, clean)
    else:
        applied = docx_service.build_new_docx(candidate, source.extracted_text, clean, out_path)
    pdf_path = docx_service.convert_to_pdf(out_path)

    report = {"applied": applied, "changes": clean, "rejected_by_safety_check": rejected,
              "source_format": source.file_type, "pdf_generated": bool(pdf_path)}
    resume = Resume(candidate_id=candidate.id,
                    original_filename=f"{safe}_{job.id}_tailored.docx", stored_filename=stored,
                    file_path=str(out_path), file_type="docx", resume_type="customized",
                    parent_resume_id=source.id, job_opportunity_id=job.id, pdf_path=pdf_path,
                    extracted_text=resume_service.extract_text(out_path, "docx"),
                    customization_report=json.dumps(report))
    db.session.add(resume)
    audit("resume.customize", "candidate", candidate.id,
          f"job={job.id} applied={applied} rejected={len(rejected)}")
    db.session.commit()
    return jsonify({"resume": serialize_resume(resume), "report": report}), 201
