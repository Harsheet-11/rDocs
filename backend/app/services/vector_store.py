import os
import logging
import threading
from typing import List, Dict, Any

import chromadb
from chromadb.config import Settings


logger = logging.getLogger(__name__)

CHROMA_HOST = os.getenv("CHROMA_HOST", "localhost")
CHROMA_PORT = int(os.getenv("CHROMA_PORT", "8001"))

_client = None
_lock = threading.Lock()


# -------------------------------------------------------------------
# ChromaDB Client
# -------------------------------------------------------------------

def get_chroma_client():
    global _client

    if _client is None:
        with _lock:
            if _client is None:
                logger.info(
                    f"Connecting to ChromaDB at {CHROMA_HOST}:{CHROMA_PORT}"
                )

                _client = chromadb.HttpClient(
                    host=CHROMA_HOST,
                    port=CHROMA_PORT,
                    settings=Settings(anonymized_telemetry=False),
                )

                logger.info("ChromaDB client initialized")

    return _client


def chroma_health_check() -> bool:
    try:
        client = get_chroma_client()

        client.list_collections()

        return True

    except Exception as e:
        logger.error(f"ChromaDB health check failed: {e}")
        return False


# -------------------------------------------------------------------
# Collections
# -------------------------------------------------------------------

def get_or_create_collection(paper_id: int):
    client = get_chroma_client()

    collection_name = f"paper_{paper_id}"

    collection = client.get_or_create_collection(
        name=collection_name,
        metadata={"paper_id": str(paper_id)},
    )

    return collection


# -------------------------------------------------------------------
# Store Chunks
# -------------------------------------------------------------------

def index_chunks(
    paper_id: int,
    chunks: List[Dict],
    embeddings: List[List[float]]
) -> None:

    if not chunks:
        logger.warning(f"No chunks to index for paper {paper_id}")
        return

    if len(chunks) != len(embeddings):
        raise ValueError(
            f"Chunks count ({len(chunks)}) must match "
            f"embeddings count ({len(embeddings)})"
        )

    collection = get_or_create_collection(paper_id)

    ids = []
    documents = []
    metadatas = []
    embeds = []

    for chunk, embedding in zip(chunks, embeddings):

        ids.append(chunk["chunk_id"])

        documents.append(chunk["text"])

        metadatas.append({
            "paper_id": str(paper_id),
            "section": chunk.get("section", "unknown"),
            "page_start": str(chunk.get("page_start", 0)),
            "page_end": str(chunk.get("page_end", 0)),
            "line_start": str(chunk.get("line_start", 0)),
            "line_end": str(chunk.get("line_end", 0)),
            "tagged_text": chunk.get(
                "tagged_text",
                chunk["text"]
            ),
            "char_count": str(chunk.get("char_count", 0)),
        })

        embeds.append(embedding)

    batch_size = 100
    total = len(ids)

    for start in range(0, total, batch_size):

        end = min(start + batch_size, total)

        collection.add(
            ids=ids[start:end],
            documents=documents[start:end],
            embeddings=embeds[start:end],
            metadatas=metadatas[start:end],
        )

        logger.info(
            f"Indexed chunks {start + 1}-{end} "
            f"of {total} for paper {paper_id}"
        )

    logger.info(
        f"Indexing complete: {total} chunks stored "
        f"for paper {paper_id}"
    )


# -------------------------------------------------------------------
# Index Checks
# -------------------------------------------------------------------

def paper_is_indexed(paper_id: int) -> bool:

    try:
        client = get_chroma_client()

        collection_name = f"paper_{paper_id}"

        collection = client.get_collection(
            name=collection_name
        )

        return collection.count() > 0

    except Exception:
        return False


def delete_paper_index(paper_id: int) -> None:

    try:
        client = get_chroma_client()

        client.delete_collection(
            name=f"paper_{paper_id}"
        )

        logger.info(
            f"Deleted ChromaDB collection for paper {paper_id}"
        )

    except Exception as e:
        logger.warning(
            f"Could not delete collection for paper {paper_id}: {e}"
        )


# -------------------------------------------------------------------
# Search Chunks
# -------------------------------------------------------------------

def search_chunks(
    paper_id: int,
    query_embedding: List[float],
    n_results: int = 10
) -> List[Dict[str, Any]]:

    collection = get_or_create_collection(paper_id)

    if collection.count() == 0:
        logger.warning(
            f"No chunks indexed for paper {paper_id}"
        )
        return []

    n_results = min(n_results, collection.count())

    results = collection.query(
        query_embeddings=[query_embedding],
        n_results=n_results,
        include=["documents", "metadatas", "distances"],
    )

    parsed_results = []

    documents = results.get("documents") or [[]]
    metadatas = results.get("metadatas") or [[]]
    distances = results.get("distances") or [[]]
    ids = results.get("ids") or [[]]

    documents = documents[0]
    metadatas = metadatas[0]
    distances = distances[0]
    ids = ids[0]

    for i in range(len(documents)):

        meta = metadatas[i]

        parsed_results.append({
            "chunk_id": ids[i],
            "text": documents[i],
            "tagged_text": meta.get(
                "tagged_text",
                documents[i]
            ),
            "section": meta.get("section", "unknown"),
            "page_start": int(str(meta.get("page_start", 0))),
            "page_end": int(str(meta.get("page_end", 0))),
            "line_start": int(str(meta.get("line_start", 0))),
            "line_end": int(str(meta.get("line_end", 0))),
            "distance": distances[i],
        })

    logger.info(
        f"Retrieved {len(parsed_results)} chunks "
        f"for paper {paper_id} "
        f"(distances: "
        f"{[round(r['distance'], 3) for r in parsed_results]})"
    )

    return parsed_results