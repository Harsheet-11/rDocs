from sentence_transformers import CrossEncoder
from typing import List, Dict, Any
import logging
import threading

logger = logging.getLogger(__name__)

from typing import Optional

_reranker_model: Optional[CrossEncoder] = None
_lock = threading.Lock()

MAX_RERANK = 20
TOP_K_DEFAULT = 5


def get_reranker() -> CrossEncoder:
    global _reranker_model

    if _reranker_model is None:
        with _lock:
            if _reranker_model is None:
                logger.info("Loading reranker model...")
                _reranker_model = CrossEncoder(
                    "cross-encoder/ms-marco-MiniLM-L-6-v2",
                    max_length=512
                )
                logger.info("Reranker model loaded")

    return _reranker_model


def rerank_chunks(
    question: str,
    chunks: List[Dict[str, Any]],
    top_k: int = TOP_K_DEFAULT
) -> List[Dict[str, Any]]:

    if not chunks:
        return []

    chunks_to_rank = chunks[:MAX_RERANK]
    model = get_reranker()

    pairs = [
        [question, chunk.get("text", "")]
        for chunk in chunks_to_rank
    ]

    scores = model.predict(pairs, show_progress_bar=False)

    scored_chunks = []
    for chunk, score in zip(chunks_to_rank, scores):
        scored_chunks.append({
            **chunk,
            "rerank_score": float(score.item() if hasattr(score, "item") else score)
        })

    scored_chunks.sort(key=lambda x: x["rerank_score"], reverse=True)

    return scored_chunks[:top_k]