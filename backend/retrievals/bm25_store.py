import math
import re
from collections import Counter


TOKEN_PATTERN = re.compile(r"[a-z0-9]+(?:[+#.\-_][a-z0-9]+)*[+#]*")


def tokenize_technical(text: str) -> list[str]:
    """Tokenize technical text while preserving identifiers like c++, c#, node.js, fastapi."""
    if not text:
        return []
    raw_tokens = TOKEN_PATTERN.findall(text.lower())
    tokens: list[str] = []
    for tok in raw_tokens:
        cleaned = tok.strip(".-_")
        if cleaned:
            tokens.append(cleaned)
    return tokens


def compute_matched_skills(target_skills: list[str], candidate_text: str) -> list[str]:
    """Return deterministic list of target JD skills present in candidate profile + GitHub facts."""
    if not target_skills:
        return []
    lowered_text = (candidate_text or "").lower()
    token_set = set(tokenize_technical(candidate_text))
    matched: list[str] = []
    for skill in target_skills:
        s = (skill or "").strip()
        if not s:
            continue
        s_lower = s.lower()
        if s_lower in token_set or re.search(rf"(?<![a-z0-9]){re.escape(s_lower)}(?![a-z0-9])", lowered_text):
            if s not in matched:
                matched.append(s)
    return matched


class BM25Store:
    """Deterministic Okapi BM25 lexical index built per job across eligible applicants."""

    def __init__(self, k1: float = 1.5, b: float = 0.75):
        self.k1 = k1
        self.b = b
        self.doc_ids: list[int] = []
        self.doc_tf: list[Counter[str]] = []
        self.doc_len: list[int] = []
        self.avgdl: float = 0.0
        self.idf: dict[str, float] = {}

    def fit(self, documents: dict[int, str]) -> "BM25Store":
        self.doc_ids = sorted(documents.keys())
        self.doc_tf = []
        self.doc_len = []
        df: Counter[str] = Counter()

        for doc_id in self.doc_ids:
            tokens = tokenize_technical(documents[doc_id])
            tf = Counter(tokens)
            self.doc_tf.append(tf)
            self.doc_len.append(len(tokens))
            for term in tf.keys():
                df[term] += 1

        n_docs = len(self.doc_ids)
        self.avgdl = (sum(self.doc_len) / n_docs) if n_docs > 0 else 0.0
        self.idf = {}
        for term, freq in df.items():
            # Robertson-Sparck Jones IDF with +1 smoothing to avoid negative/zero collapse on small pools
            self.idf[term] = math.log(1.0 + (n_docs - freq + 0.5) / (freq + 0.5))
        return self

    def score_query(self, query_text: str) -> dict[int, float]:
        if not self.doc_ids:
            return {}
        query_tokens = tokenize_technical(query_text)
        if not query_tokens:
            return {doc_id: 0.0 for doc_id in self.doc_ids}

        scores: dict[int, float] = {}
        avgdl = self.avgdl if self.avgdl > 0 else 1.0

        for idx, doc_id in enumerate(self.doc_ids):
            tf = self.doc_tf[idx]
            dl = self.doc_len[idx]
            doc_score = 0.0
            for q_term in query_tokens:
                if q_term not in tf:
                    continue
                freq = tf[q_term]
                idf = self.idf.get(q_term, 0.0)
                denom = freq + self.k1 * (1.0 - self.b + self.b * (dl / avgdl))
                doc_score += idf * ((freq * (self.k1 + 1.0)) / denom)
            scores[doc_id] = float(doc_score)
        return scores
