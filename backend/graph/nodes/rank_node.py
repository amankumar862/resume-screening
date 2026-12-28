from graph.state import ScoringState
from retrievals.hybrid_ranker import combine_hybrid_scores


def rank_node(state: ScoringState) -> ScoringState:
    """Combine normalized BM25 (50%) and Cosine (50%) scores deterministically."""
    bm25_raw = state.get("bm25_raw") or {}
    cosine_raw = state.get("cosine_raw") or {}
    matched_skills_map = state.get("matched_skills_map") or {}
    eligible_by_id = {
        int(app["application_id"]): app for app in (state.get("eligible_applicants") or [])
    }

    ranked = combine_hybrid_scores(bm25_raw, cosine_raw)
    enriched_ranked: list[dict] = []
    for item in ranked:
        app_id = item["application_id"]
        app_meta = eligible_by_id.get(app_id, {})
        enriched_ranked.append(
            {
                **item,
                "matched_skills": matched_skills_map.get(app_id, []),
                "github_evidence": app_meta.get("github_evidence") or {},
                "eligibility_audit": app_meta.get("eligibility_audit") or {},
            }
        )

    return {"ranked_results": enriched_ranked}
