from sentence_transformers import SentenceTransformer
from typing import List
import numpy as np
import logging

logger = logging.getLogger(__name__)

_embedding_model: SentenceTransformer | None = None

# Load and cache embedding model s user does not need to wait extra seconds for each embedding inorder for the model to load
def get_embedding_model() -> SentenceTransformer:
    global _embedding_model

    if _embedding_model is None:
        logger.info("Loading embedding model...")
        _embedding_model = SentenceTransformer("all-MiniLM-L6-v2")

    return _embedding_model

#   Convert a single text into an embedding vector.
def embed_text(text: str) -> List[float]:

    model = get_embedding_model()
    return model.encode(
        text,
        show_progress_bar=False,
        convert_to_numpy=True,
        normalize_embeddings=True,
    ).tolist()

#   Convert multiple texts into embedding vectors.
def embed_texts(texts: List[str], batch_size: int = 32) -> List[List[float]]:
    
    if not texts:
        return []

    model = get_embedding_model()

    embeddings = model.encode(
        texts,
        batch_size=batch_size,
        show_progress_bar=len(texts) > 10,
        convert_to_numpy=True,
        normalize_embeddings=True,
    )

    logger.info(
        "Embedded %d texts into %d-dimensional vectors",
        len(texts),
        embeddings.shape[1],
    )

    return embeddings.tolist()

#    Compute cosine similarity between two embeddings.
def compute_similarity(
    embedding1: List[float],
    embedding2: List[float],
) -> float:
    a = np.asarray(embedding1, dtype=np.float32)
    b = np.asarray(embedding2, dtype=np.float32)

    denominator = np.linalg.norm(a) * np.linalg.norm(b)

    if denominator == 0:
        return 0.0

    return float(np.dot(a, b) / denominator)