from graph.state import ScoringState
from retrievals.bm25_store import BM25Store, compute_matched_skills


def retrieve_node(state: ScoringState) -> ScoringState:
    """Build per-job BM25 index on the frozen eligible pool and compute matched skills."""
    candidate_texts = state.get("candidate_texts") or {}
    target_skills = state.get("target_skills") or []
    jd_text = state.get("jd_text") or ""

    query_text = " ".join([jd_text, " ".join(target_skills)]).strip()
    bm25 = BM25Store().fit(candidate_texts)
    bm25_raw = bm25.score_query(query_text)

    matched_skills_map = {
        app_id: compute_matched_skills(target_skills, text)
        for app_id, text in candidate_texts.items()
    }

    return {
        "bm25_raw": bm25_raw,
        "matched_skills_map": matched_skills_map,
    }
