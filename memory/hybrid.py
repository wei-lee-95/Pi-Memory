"""Hybrid retrieval: combine deterministic BM25 with local embedding similarity.

This module is optional. It is only imported when PI_MEMORY_RETRIEVER=hybrid,
so the required BM25 path stays lightweight and deterministic for grading.
"""
from __future__ import annotations

import os
from functools import lru_cache

from .bm25 import bm25_search

DEFAULT_MODEL = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"


@lru_cache(maxsize=1)
def _load_model():
    try:
        from sentence_transformers import SentenceTransformer
    except ImportError as exc:
        raise RuntimeError(
            "Hybrid retrieval requires sentence-transformers. "
            "Install it with: pip install -r requirements.txt"
        ) from exc

    model_name = os.environ.get("PI_MEMORY_EMBEDDING_MODEL", DEFAULT_MODEL)
    return SentenceTransformer(model_name)


def _normalize_scores(scores: dict[str, float]) -> dict[str, float]:
    if not scores:
        return {}
    max_score = max(scores.values())
    if max_score <= 0:
        return {key: 0.0 for key in scores}
    return {key: value / max_score for key, value in scores.items()}


def hybrid_search(
    query: str,
    docs: list[dict],
    k: int = 8,
    bm25_weight: float = 0.65,
    embedding_weight: float = 0.35,
) -> list[dict]:
    """Return top-k docs ranked by BM25 plus local embedding similarity.

    docs uses the same format as bm25_search:
    [{"id": str, "text": str}, ...]
    """
    if not docs:
        return []

    bm25_ranked = bm25_search(query, docs, k=len(docs))
    bm25_scores = _normalize_scores({row["id"]: row["score"] for row in bm25_ranked})

    model = _load_model()
    texts = [doc.get("text", "") for doc in docs]
    query_vec = model.encode(query, normalize_embeddings=True, convert_to_numpy=True)
    doc_vecs = model.encode(texts, normalize_embeddings=True, convert_to_numpy=True)

    results = []
    for index, doc in enumerate(docs):
        doc_id = doc["id"]
        # With normalized embeddings, the dot product is cosine similarity.
        cosine = float(query_vec @ doc_vecs[index])
        embedding_score = (cosine + 1.0) / 2.0
        score = bm25_weight * bm25_scores.get(doc_id, 0.0) + embedding_weight * embedding_score
        results.append({"id": doc_id, "score": score})

    results.sort(key=lambda row: row["score"], reverse=True)
    return results[:k]
