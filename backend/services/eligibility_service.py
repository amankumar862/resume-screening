from sqlalchemy.orm import Session

from graph.pipeline import build_jd_scoring_text, check_candidate_eligibility
from models import Application, ApplicationScore, AuditLog, JobPosting
from services.application_snapshot import get_application_scoring_data
from retrievals.faiss_store import compute_candidate_cosine


def reevaluate_job_applications(session: Session, job: JobPosting, *, actor_id: int | None = None) -> dict:
    """
    Deterministically re-evaluate existing applications when a job's hard cutoffs change.
    Logs changes to AuditLog.
    """
    apps = session.query(Application).filter_by(job_id=job.id).all()
    jd_text = build_jd_scoring_text(
        role=job.role,
        requirement=job.requirement,
        target_skills=job.target_skills,
    )

    changed_count = 0
    newly_eligible = 0
    newly_ineligible = 0

    for app in apps:
        if not app.candidate:
            continue
        candidate_data = get_application_scoring_data(app)
        ok, reason, audit = check_candidate_eligibility(
            candidate_cgpa=candidate_data["cgpa"],
            candidate_passout_year=candidate_data["passout_year"],
            candidate_exp_years=candidate_data["experience_years"],
            min_cgpa=job.min_cgpa,
            allowed_grad_years=job.allowed_grad_years or [],
            min_exp_years=job.min_exp_years,
        )
        if app.eligible != ok or app.ineligible_reason != reason:
            changed_count += 1
            if ok and not app.eligible:
                newly_eligible += 1
            elif not ok and app.eligible:
                newly_ineligible += 1

        app.eligible = ok
        app.ineligible_reason = reason

        if ok:
            if not app.score:
                cosine_raw = compute_candidate_cosine(jd_text, candidate_data["scoring_text"])
                session.add(
                    ApplicationScore(
                        application_id=app.id,
                        cosine_raw=cosine_raw,
                        github_evidence=candidate_data["github_data"],
                        eligibility_audit=audit,
                    )
                )
            else:
                app.score.eligibility_audit = audit

    summary = {
        "job_id": job.id,
        "total_applications": len(apps),
        "changed_count": changed_count,
        "newly_eligible": newly_eligible,
        "newly_ineligible": newly_ineligible,
    }
    session.add(
        AuditLog(
            actor_id=actor_id,
            entity_type="job_posting",
            entity_id=job.id,
            action="reevaluate_eligibility",
            details=summary,
        )
    )
    return summary
