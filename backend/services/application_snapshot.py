from pathlib import Path
from typing import Any

from graph.pipeline import build_candidate_scoring_text
from models import CandidateProfile, Document
from providers.db_provider import decode_pii_snapshot, encode_pii_snapshot, read_pii_vault


SNAPSHOT_VERSION = 1


def create_application_snapshot(session, candidate: CandidateProfile, document: Document | None) -> dict[str, Any]:
    pii = read_pii_vault(session, candidate.id)
    candidate_snapshot = {
        "id": candidate.id,
        "user_id": candidate.user_id,
        "email": candidate.user.email if candidate.user else None,
        "usn": candidate.usn,
        "college": candidate.college,
        "department": candidate.department,
        "semester": candidate.semester,
        "cgpa": candidate.cgpa,
        "passout_year": candidate.passout_year,
        "experience_years": candidate.experience_years,
        "skills": list(candidate.skills or []),
        "programming_languages": list(candidate.programming_languages or []),
        "achievements": list(candidate.achievements or []),
        "resume_summary": candidate.resume_summary,
        "pii": encode_pii_snapshot(pii),
    }
    resume_snapshot = None
    if document:
        resume_snapshot = {
            "id": document.id,
            "file_name": document.file_name,
            "extracted_text": document.extracted_text,
            "sanitized_text": document.sanitized_text,
            "parsed_data": document.parsed_data or {},
            "github_data": document.github_data or {},
        }

    scoring_text = build_candidate_scoring_text(
        skills=candidate_snapshot["skills"],
        programming_languages=candidate_snapshot["programming_languages"],
        achievements=candidate_snapshot["achievements"],
        resume_summary=candidate_snapshot["resume_summary"],
        sanitized_text=resume_snapshot["sanitized_text"] if resume_snapshot else None,
        github_data=resume_snapshot["github_data"] if resume_snapshot else None,
    )
    return {
        "version": SNAPSHOT_VERSION,
        "candidate": candidate_snapshot,
        "resume": resume_snapshot,
        "scoring_text": scoring_text,
    }


def get_application_scoring_data(application) -> dict[str, Any]:
    """Return frozen application-time candidate inputs, with a legacy fallback."""
    snapshot = application.profile_snapshot or {}
    candidate = snapshot.get("candidate")
    resume = snapshot.get("resume")
    if snapshot.get("version") == SNAPSHOT_VERSION and candidate:
        resume = resume or {}
        return {
            "cgpa": candidate.get("cgpa"),
            "passout_year": candidate.get("passout_year"),
            "experience_years": candidate.get("experience_years"),
            "scoring_text": snapshot.get("scoring_text") or "",
            "github_data": resume.get("github_data") or {},
        }

    current = application.candidate
    document = application.resume
    if not current:
        return {
            "cgpa": None,
            "passout_year": None,
            "experience_years": 0.0,
            "scoring_text": "",
            "github_data": {},
        }
    github_data = document.github_data if document else {}
    return {
        "cgpa": current.cgpa,
        "passout_year": current.passout_year,
        "experience_years": current.experience_years,
        "scoring_text": build_candidate_scoring_text(
            skills=current.skills,
            programming_languages=current.programming_languages,
            achievements=current.achievements,
            resume_summary=current.resume_summary,
            sanitized_text=document.sanitized_text if document else None,
            github_data=github_data,
        ),
        "github_data": github_data or {},
    }


def get_application_resume_summary(application) -> dict[str, Any] | None:
    snapshot = application.profile_snapshot or {}
    resume = snapshot.get("resume") if snapshot.get("version") == SNAPSHOT_VERSION else None
    if resume:
        data = dict(resume)
        document = application.resume
        data["has_file"] = bool(document and document.blob_file and Path(document.blob_file).is_file())
        return data

    document = application.resume
    if not document:
        return None
    return {
        "id": document.id,
        "file_name": document.file_name,
        "extracted_text": document.extracted_text,
        "sanitized_text": document.sanitized_text,
        "parsed_data": document.parsed_data or {},
        "github_data": document.github_data or {},
        "has_file": bool(document.blob_file and Path(document.blob_file).is_file()),
    }


def get_application_candidate_pii(application) -> dict[str, Any]:
    snapshot = application.profile_snapshot or {}
    candidate = snapshot.get("candidate") if snapshot.get("version") == SNAPSHOT_VERSION else None
    if candidate:
        return decode_pii_snapshot(candidate.get("pii"))
    return {}
