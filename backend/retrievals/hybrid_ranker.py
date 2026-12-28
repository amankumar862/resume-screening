from config import Config


def min_max_normalize(raw_scores: dict[int, float]) -> dict[int, float]:
    """
    Safe min-max normalization to [0.0, 1.0].
    When max == min: returns 1.0 if value > 0 else 0.0.
    """
    if not raw_scores:
        return {}
    values = list(raw_scores.values())
    min_v = min(values)
    max_v = max(values)
    if max_v == min_v:
        fill = 1.0 if max_v > 0.0 else 0.0
        return {k: fill for k in raw_scores}
    span = max_v - min_v
    return {k: (v - min_v) / span for k, v in raw_scores.items()}


def combine_hybrid_scores(
    bm25_raw: dict[int, float],
    cosine_raw: dict[int, float],
    weight_bm25: float | None = None,
    weight_cosine: float | None = None,
) -> list[dict]:
    """
    Deterministically normalize BM25 and Cosine scores to [0, 1] and compute:
    S_final = w_bm25 * S_bm25 + w_cosine * S_cosine
    """
    w_b = Config.HYBRID_WEIGHT_BM25 if weight_bm25 is None else weight_bm25
    w_c = Config.HYBRID_WEIGHT_COSINE if weight_cosine is None else weight_cosine
    total_w = w_b + w_c
    if total_w > 0:
        w_b = w_b / total_w
        w_c = w_c / total_w

    app_ids = sorted(set(bm25_raw.keys()) | set(cosine_raw.keys()))
    bm25_input = {app_id: float(bm25_raw.get(app_id, 0.0)) for app_id in app_ids}
    cosine_input = {app_id: float(cosine_raw.get(app_id, 0.0)) for app_id in app_ids}

    bm25_norm = min_max_normalize(bm25_input)
    cosine_norm = min_max_normalize(cosine_input)

    ranked: list[dict] = []
    for app_id in app_ids:
        b_n = bm25_norm[app_id]
        c_n = cosine_norm[app_id]
        hybrid = w_b * b_n + w_c * c_n
        ranked.append(
            {
                "application_id": app_id,
                "bm25_raw": bm25_input[app_id],
                "cosine_raw": cosine_input[app_id],
                "bm25_score": b_n,
                "cosine_score": c_n,
                "hybrid_score": hybrid,
            }
        )

    ranked.sort(
        key=lambda r: (
            -round(r["hybrid_score"], 8),
            -round(r["bm25_score"], 8),
            -round(r["cosine_score"], 8),
            r["application_id"],
        )
    )
    return ranked
