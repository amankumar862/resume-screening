import faiss
import numpy as np

from graph.utils.text_utils import chunk_text
from providers.llm_provider import LLMProvider


def _embed_query_vector(jd_text: str, llm_provider: LLMProvider) -> np.ndarray:
    """Embed JD text chunks and mean-pool into a single L2-normalized query vector."""
    chunks = chunk_text(jd_text)
    mat = llm_provider.embed_texts(chunks)
    mean_vec = np.mean(mat, axis=0, keepdims=True).astype(np.float32)
    norm = np.linalg.norm(mean_vec, axis=1, keepdims=True)
    if norm[0, 0] > 0:
        mean_vec /= norm
    return mean_vec


def _aggregate_chunk_scores(scores: list[float]) -> float:
    """Deterministic aggregation over chunk cosine similarities (top-2 mean, clamped >= 0)."""
    if not scores:
        return 0.0
    ordered = sorted((max(0.0, float(s)) for s in scores), reverse=True)
    top_k = ordered[: min(2, len(ordered))]
    return float(sum(top_k) / len(top_k))


def compute_candidate_cosine(
    jd_text: str,
    candidate_text: str,
    llm_provider: LLMProvider | None = None,
) -> float:
    """Compute deterministic FAISS cosine similarity between a single candidate profile and JD."""
    provider = llm_provider or LLMProvider()
    cand_chunks = chunk_text(candidate_text)
    cand_vecs = llm_provider_embed(provider, cand_chunks)
    query_vec = _embed_query_vector(jd_text, provider)

    dim = cand_vecs.shape[1]
    index = faiss.IndexFlatIP(dim)
    index.add(cand_vecs)
    sims, _ = index.search(query_vec, len(cand_chunks))
    return _aggregate_chunk_scores(sims[0].tolist())


def llm_provider_embed(provider: LLMProvider, chunks: list[str]) -> np.ndarray:
    arr = np.asarray(provider.embed_texts(chunks), dtype=np.float32)
    if arr.ndim == 1:
        arr = arr.reshape(1, -1)
    return arr


class FaissJobStore:
    """Per-job FAISS IndexFlatIP builder and deterministic cosine scorer."""

    def __init__(self, llm_provider: LLMProvider | None = None):
        self.llm_provider = llm_provider or LLMProvider()

    def score_pool(
        self,
        jd_text: str,
        candidate_texts_by_app_id: dict[int, str],
    ) -> dict[int, float]:
        if not candidate_texts_by_app_id:
            return {}

        query_vec = _embed_query_vector(jd_text, self.llm_provider)

        all_chunks: list[str] = []
        chunk_owner: list[int] = []
        for app_id in sorted(candidate_texts_by_app_id.keys()):
            chunks = chunk_text(candidate_texts_by_app_id[app_id])
            for chunk in chunks:
                all_chunks.append(chunk)
                chunk_owner.append(app_id)

        chunk_vecs = llm_provider_embed(self.llm_provider, all_chunks)
        dim = chunk_vecs.shape[1]
        index = faiss.IndexFlatIP(dim)
        index.add(chunk_vecs)

        sims, indices = index.search(query_vec, len(all_chunks))
        per_app_scores: dict[int, list[float]] = {app_id: [] for app_id in candidate_texts_by_app_id}
        for idx, sim in zip(indices[0].tolist(), sims[0].tolist()):
            if 0 <= idx < len(chunk_owner):
                per_app_scores[chunk_owner[idx]].append(float(sim))

        return {
            app_id: _aggregate_chunk_scores(scores)
            for app_id, scores in per_app_scores.items()
        }
