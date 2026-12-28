from typing import Any

from graph.state import ScoringState


def check_candidate_eligibility(
    *,
    candidate_cgpa: float | None,
    candidate_passout_year: int | None,
    candidate_exp_years: float | None,
    min_cgpa: float,
    allowed_grad_years: list[int],
    min_exp_years: float,
) -> tuple[bool, str | None, dict[str, Any]]:
    """
    Deterministic SQL-aligned eligibility gatekeeper.
    Returns (eligible, ineligible_reason, audit_dict).
    """
    reasons: list[str] = []
    exp_val = float(candidate_exp_years or 0.0)
    min_cgpa_val = float(min_cgpa or 0.0)
    min_exp_val = float(min_exp_years or 0.0)
    allowed_years = [int(y) for y in (allowed_grad_years or [])]

    cgpa_ok = True
    if min_cgpa_val > 0.0:
        if candidate_cgpa is None:
            cgpa_ok = False
            reasons.append(f"CGPA missing (required >= {min_cgpa_val:.2f})")
        elif float(candidate_cgpa) < min_cgpa_val:
            cgpa_ok = False
            reasons.append(f"CGPA {float(candidate_cgpa):.2f} below cutoff {min_cgpa_val:.2f}")

    year_ok = True
    if allowed_years:
        if candidate_passout_year is None:
            year_ok = False
            reasons.append(f"Graduation year missing (allowed: {allowed_years})")
        elif int(candidate_passout_year) not in allowed_years:
            year_ok = False
            reasons.append(f"Graduation year {candidate_passout_year} not in allowed {allowed_years}")

    exp_ok = True
    if min_exp_val > 0.0:
        if exp_val < min_exp_val:
            exp_ok = False
            reasons.append(f"Experience {exp_val:.1f} yrs below minimum {min_exp_val:.1f} yrs")

    eligible = cgpa_ok and year_ok and exp_ok
    audit = {
        "eligible": eligible,
        "checks": {
            "cgpa": {"passed": cgpa_ok, "actual": candidate_cgpa, "required_min": min_cgpa_val},
            "graduation_year": {
                "passed": year_ok,
                "actual": candidate_passout_year,
                "allowed": allowed_years,
            },
            "experience_years": {"passed": exp_ok, "actual": exp_val, "required_min": min_exp_val},
        },
    }
    reason_text = "; ".join(reasons) if reasons else None
    return eligible, reason_text, audit


def eligibility_node(state: ScoringState) -> ScoringState:
    """Filter applicants deterministically against job cutoffs before vectorization."""
    min_cgpa = float(state.get("min_cgpa") or 0.0)
    allowed_years = state.get("allowed_grad_years") or []
    min_exp = float(state.get("min_exp_years") or 0.0)

    eligible_list: list[dict[str, Any]] = []
    ineligible_list: list[dict[str, Any]] = []

    for app in state.get("applicants") or []:
        ok, reason, audit = check_candidate_eligibility(
            candidate_cgpa=app.get("cgpa"),
            candidate_passout_year=app.get("passout_year"),
            candidate_exp_years=app.get("experience_years"),
            min_cgpa=min_cgpa,
            allowed_grad_years=allowed_years,
            min_exp_years=min_exp,
        )
        enriched = {**app, "eligible": ok, "ineligible_reason": reason, "eligibility_audit": audit}
        if ok:
            eligible_list.append(enriched)
        else:
            ineligible_list.append(enriched)

    return {
        "eligible_applicants": eligible_list,
        "ineligible_applicants": ineligible_list,
    }
