from graph.state import ScoringState
from retrievals.faiss_store import FaissJobStore


def vectorize_node(state: ScoringState) -> ScoringState:
    """Build FAISS index over eligible sanitized profiles + verified GitHub facts and compute cosine similarity."""
    eligible = state.get("eligible_applicants") or []
    jd_text = state.get("jd_text") or ""

    candidate_texts: dict[int, str] = {}
    precomputed_cosine: dict[int, float] = {}
    missing_texts: dict[int, str] = {}

    for app in eligible:
        app_id = int(app["application_id"])
        text = app.get("scoring_text") or ""
        candidate_texts[app_id] = text
        if app.get("cosine_raw") is not None:
            precomputed_cosine[app_id] = float(app["cosine_raw"])
        else:
            missing_texts[app_id] = text

    cosine_raw = dict(precomputed_cosine)
    if missing_texts:
        store = FaissJobStore()
        computed = store.score_pool(jd_text, missing_texts)
        cosine_raw.update(computed)

    return {
        "candidate_texts": candidate_texts,
        "cosine_raw": cosine_raw,
    }
