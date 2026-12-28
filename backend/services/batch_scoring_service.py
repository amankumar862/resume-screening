import logging
from datetime import timedelta
from typing import Any
from uuid import uuid4

from sqlalchemy import or_

from config import Config
from graph.pipeline import build_jd_scoring_text, scoring_graph
from middleware.error_handler import ConflictError, NotFoundError
from models import Application, ApplicationScore, AuditLog, JobPosting, utcnow
from providers.db_provider import get_session
from services.application_snapshot import get_application_scoring_data


logger = logging.getLogger(__name__)


def _claim_job_for_scoring(job_id: int, *, automatic: bool) -> str:
    now = utcnow()
    stale_before = now - timedelta(seconds=Config.EXPIRED_JOB_SCORER_LEASE_SECONDS)
    lock_token = uuid4().hex
    with get_session() as session:
        job = session.get(JobPosting, job_id)
        if not job:
            raise NotFoundError("Job posting not found")
        if automatic and job.status != "open":
            raise ConflictError("Job is no longer open")
        query = session.query(JobPosting).filter(
            JobPosting.id == job_id,
            or_(JobPosting.scoring_locked_at.is_(None), JobPosting.scoring_locked_at <= stale_before),
        )
        values = {"scoring_locked_at": now}
        values["scoring_lock_token"] = lock_token
        if automatic:
            values["scoring_attempts"] = JobPosting.scoring_attempts + 1
        if query.update(values, synchronize_session=False) != 1:
            raise ConflictError("Scoring is already in progress for this job")
        return lock_token


def _record_scoring_failure(job_id: int, error: Exception, lock_token: str) -> None:
    now = utcnow()
    logger.exception("Scoring failed for job %s", job_id, exc_info=error)
    with get_session() as session:
        job = (
            session.query(JobPosting)
            .filter(JobPosting.id == job_id, JobPosting.scoring_lock_token == lock_token)
            .first()
        )
        if not job:
            return
        job.scoring_locked_at = None
        job.scoring_lock_token = None
        job.scoring_last_error = str(error)[:2000]
        if job.status == "open" and job.valid_till and job.valid_till <= now:
            attempt = max(1, job.scoring_attempts)
            delay = min(
                Config.EXPIRED_JOB_SCORER_RETRY_BASE_SECONDS * (2 ** min(attempt - 1, 20)),
                Config.EXPIRED_JOB_SCORER_RETRY_MAX_SECONDS,
            )
            job.scoring_next_attempt_at = now + timedelta(seconds=delay)


def run_batch_scoring_for_job(
    job_id: int,
    *,
    actor_id: int | None = None,
    mark_scored: bool = True,
    lock_acquired: bool = False,
    automatic: bool = False,
    lock_token: str | None = None,
) -> dict[str, Any]:
    """
    Execute deterministic scoring using application-time candidate and resume data.
    A database lease prevents concurrent workers from scoring the same job.
    """
    if not lock_acquired:
        lock_token = _claim_job_for_scoring(job_id, automatic=automatic)
    elif not lock_token:
        raise ValueError("A scoring lock token is required when the lock is already acquired")

    try:
        with get_session() as session:
            job = session.get(JobPosting, job_id)
            if not job:
                raise NotFoundError("Job posting not found")
            if automatic and job.status != "open":
                session.query(JobPosting).filter(
                    JobPosting.id == job_id,
                    JobPosting.scoring_lock_token == lock_token,
                ).update(
                    {"scoring_locked_at": None, "scoring_lock_token": None},
                    synchronize_session=False,
                )
                return {
                    "job_id": job.id,
                    "status": job.status,
                    "skipped": True,
                    "reason": "Job is no longer open",
                }

            apps = session.query(Application).filter_by(job_id=job.id).order_by(Application.id.asc()).all()
            jd_text = build_jd_scoring_text(
                role=job.role,
                requirement=job.requirement,
                target_skills=job.target_skills,
            )

            applicant_payloads: list[dict[str, Any]] = []
            app_by_id: dict[int, Application] = {}
            for app in apps:
                if not app.candidate:
                    continue
                app_by_id[app.id] = app
                candidate_data = get_application_scoring_data(app)
                applicant_payloads.append(
                    {
                        "application_id": app.id,
                        "candidate_id": app.candidate_id,
                        "cgpa": candidate_data["cgpa"],
                        "passout_year": candidate_data["passout_year"],
                        "experience_years": candidate_data["experience_years"],
                        "scoring_text": candidate_data["scoring_text"],
                        "cosine_raw": None,
                        "github_evidence": candidate_data["github_data"],
                    }
                )

            state = scoring_graph.invoke(
                {
                    "job_id": job.id,
                    "jd_text": jd_text,
                    "target_skills": job.target_skills or [],
                    "min_cgpa": job.min_cgpa,
                    "allowed_grad_years": job.allowed_grad_years or [],
                    "min_exp_years": job.min_exp_years,
                    "applicants": applicant_payloads,
                }
            )

            now = utcnow()
            for item in state.get("ineligible_applicants") or []:
                app = app_by_id.get(item["application_id"])
                if app:
                    app.eligible = False
                    app.ineligible_reason = item.get("ineligible_reason")

            ranked_results = state.get("ranked_results") or []
            for ranked in ranked_results:
                app = app_by_id.get(ranked["application_id"])
                if not app:
                    continue
                app.eligible = True
                app.ineligible_reason = None

                score_row = app.score
                if not score_row:
                    score_row = ApplicationScore(application_id=app.id)
                    session.add(score_row)

                score_row.bm25_raw = ranked["bm25_raw"]
                score_row.cosine_raw = ranked["cosine_raw"]
                score_row.bm25_score = ranked["bm25_score"]
                score_row.cosine_score = ranked["cosine_score"]
                score_row.hybrid_score = ranked["hybrid_score"]
                score_row.matched_skills = ranked.get("matched_skills") or []
                score_row.github_evidence = ranked.get("github_evidence") or {}
                score_row.eligibility_audit = ranked.get("eligibility_audit") or {}
                score_row.scored_at = now

            final_status = "scored" if mark_scored and job.status != "banned" else job.status
            session.flush()
            status_update = {
                "scoring_locked_at": None,
                "scoring_lock_token": None,
                "scoring_next_attempt_at": None,
                "scoring_last_error": None,
            }
            if final_status != job.status:
                status_update["status"] = final_status
            lease_released = (
                session.query(JobPosting)
                .filter(
                    JobPosting.id == job_id,
                    JobPosting.scoring_lock_token == lock_token,
                    JobPosting.status == job.status,
                )
                .update(status_update, synchronize_session=False)
            )
            if lease_released != 1:
                raise ConflictError("Scoring lease was lost or the job status changed")

            summary = {
                "job_id": job.id,
                "total_applicants": len(applicant_payloads),
                "eligible_count": len(ranked_results),
                "ineligible_count": len(state.get("ineligible_applicants") or []),
                "status": final_status,
                "scored_at": now.isoformat(),
            }

            session.add(
                AuditLog(
                    actor_id=actor_id,
                    entity_type="job_posting",
                    entity_id=job.id,
                    action="batch_hybrid_scoring",
                    details=summary,
                )
            )

            return {
                **summary,
                "ranked_results": ranked_results,
            }
    except Exception as error:
        _record_scoring_failure(job_id, error, lock_token)
        raise


def score_expired_open_jobs() -> list[dict[str, Any]]:
    """Claim and score due expired jobs, leaving failed jobs eligible for retry."""
    now = utcnow()
    lease_expired_before = now - timedelta(seconds=Config.EXPIRED_JOB_SCORER_LEASE_SECONDS)
    with get_session() as session:
        candidate_ids = [
            row[0]
            for row in session.query(JobPosting.id)
            .filter(
                JobPosting.status == "open",
                JobPosting.valid_till.isnot(None),
                JobPosting.valid_till <= now,
                or_(JobPosting.scoring_next_attempt_at.is_(None), JobPosting.scoring_next_attempt_at <= now),
                or_(JobPosting.scoring_locked_at.is_(None), JobPosting.scoring_locked_at <= lease_expired_before),
            )
            .order_by(JobPosting.valid_till.asc(), JobPosting.id.asc())
            .limit(100)
            .all()
        ]

    results: list[dict[str, Any]] = []
    for job_id in candidate_ids:
        try:
            lock_token = _claim_job_for_scoring(job_id, automatic=True)
            results.append(
                run_batch_scoring_for_job(
                    job_id,
                    mark_scored=True,
                    lock_acquired=True,
                    automatic=True,
                    lock_token=lock_token,
                )
            )
        except ConflictError:
            continue
        except Exception as error:
            results.append(
                {
                    "job_id": job_id,
                    "status": "retry_scheduled",
                    "error": str(error),
                }
            )
    return results
