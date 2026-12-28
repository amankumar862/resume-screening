from typing import Any, Optional, TypedDict


class IntakeState(TypedDict, total=False):
    candidate_id: int
    doc_id: Optional[int]
    file_name: str
    raw_text: str
    sanitized_text: str
    pii_contacts: dict[str, Any]
    parsed_data: dict[str, Any]
    parse_provider: str
    github_facts: dict[str, Any]


class ScoringState(TypedDict, total=False):
    job_id: int
    jd_text: str
    target_skills: list[str]
    min_cgpa: float
    allowed_grad_years: list[int]
    min_exp_years: float
    applicants: list[dict[str, Any]]
    eligible_applicants: list[dict[str, Any]]
    ineligible_applicants: list[dict[str, Any]]
    candidate_texts: dict[int, str]
    cosine_raw: dict[int, float]
    bm25_raw: dict[int, float]
    matched_skills_map: dict[int, list[str]]
    ranked_results: list[dict[str, Any]]
