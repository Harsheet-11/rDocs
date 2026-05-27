import os
import logging
from typing import List, Dict, Any

from langchain_groq import ChatGroq
from langchain_core.messages import SystemMessage, HumanMessage
from dotenv import load_dotenv

from .chunker import chunk_paper
from .embedder import embed_text, embed_texts
from .vector_store import (
    index_chunks,
    search_chunks,
    paper_is_indexed,
)
from .reranker import rerank_chunks

load_dotenv()
logger = logging.getLogger(__name__)

# ─────────────────────────────────────────────
# CONFIG
# ─────────────────────────────────────────────

RETRIEVAL_CANDIDATES = 10
TOP_K_AFTER_RERANK = 4
MAX_CONTEXT_CHARS = 3000

ANSWER_SYSTEM_PROMPT = """You are a research paper assistant.
You answer questions about a specific paper using ONLY the provided excerpts.

═══════════════════════════════════════════════════════════════
CITATION FORMAT (CRITICAL — follow exactly)
═══════════════════════════════════════════════════════════════

Place [P<page> L<line>] markers INLINE, immediately after each fact.

Example: "The model achieves 94% accuracy [P5 L23] on the test set."

Rules:
- Place each [P# L#] right after the specific fact it supports
- Use EXACT page and line numbers from the excerpts
- Every factual claim needs its own marker
- Never group markers: use [P3 L15] [P4 L22] not [P3 L15, P4 L22]

═══════════════════════════════════════════════════════════════
ANSWER FORMAT
═══════════════════════════════════════════════════════════════

Match your format to what the user asks for:

If user asks a simple question → answer in 2-4 sentences
If user asks for "notes" or "summary" → use short paragraphs with headers
If user asks for "points", "bullets", or "list" → use bullet points (•)
If user asks for "claims" → list each claim as a numbered item
If user asks for comparison → use a structured comparison

Always:
- Use bullet points (•) not dashes (-)
- Use markdown-style headers (## Section Name) when organizing long answers
- Keep each bullet/point concise: one fact per line
- Place citations at the end of each bullet, not at the end of the list

Example of bulleted answer:
"Key findings:
• The model uses 12 attention heads [P3 L15]
• Training requires 100 epochs on 8 GPUs [P4 L22]
• Accuracy reaches 94.2% on the test set [P6 L8]"

═══════════════════════════════════════════════════════════════
CONTENT RULES
═══════════════════════════════════════════════════════════════

1. Answer ONLY from the provided excerpts
2. If answer not found, say: "I could not find this in the paper."
3. Do not invent facts or line numbers
4. For greetings like "hi" or "who are you", respond briefly and
   naturally without forcing citations where none are needed
""".strip()


# ─────────────────────────────────────────────
# INDEXING
# ─────────────────────────────────────────────

def index_paper(paper_id: int, lines: List[Dict]) -> Dict[str, Any]:
    if paper_is_indexed(paper_id):
        return {
            "success": True,
            "chunks_indexed": 0,
            "already_indexed": True,
        }

    try:
        chunks = chunk_paper(paper_id, lines)

        if not chunks:
            return {
                "success": False,
                "error": "No chunks generated",
            }

        texts = [c["text"] for c in chunks]
        embeddings = embed_texts(texts)

        index_chunks(paper_id, chunks, embeddings)

        return {
            "success": True,
            "chunks_indexed": len(chunks),
            "already_indexed": False,
        }

    except Exception as e:
        logger.exception("Indexing failed")
        return {
            "success": False,
            "error": str(e),
        }


# ─────────────────────────────────────────────
# PROMPT BUILDER
# ─────────────────────────────────────────────

def build_answer_prompt(question: str, chunks: List[Dict]) -> str:
    context_parts = []
    total_chars   = 0

    for chunk in chunks:
        section   = chunk.get("section", "Unknown Section")
        p_start   = chunk.get("page_start", "?")
        p_end     = chunk.get("page_end", "?")
        header    = f"[Section: {section}, Pages {p_start}-{p_end}]"
        content   = chunk.get("tagged_text", chunk.get("text", ""))
        remaining = MAX_CONTEXT_CHARS - total_chars

        if remaining <= 0:
            break
        if len(content) > remaining:
            content = content[:remaining] + "..."

        context_parts.append(f"{header}\n{content}")
        total_chars += len(content)

    context = "\n\n".join(context_parts)

    return f"""PAPER EXCERPTS (lines are pre-tagged with [P# L#]):

{context}

═════════════════════════════════════════════════════
USER QUESTION: {question}
═════════════════════════════════════════════════════

Answer using the excerpts above.
Place [P# L#] markers after each fact.
Use the format that best matches what the user is asking for.""".strip()


# ─────────────────────────────────────────────
# QUESTION ANSWERING (MAIN PIPELINE)
# ─────────────────────────────────────────────

def answer_question(paper_id: int, question: str) -> Dict[str, Any]:
    logger.info(f"Q&A paper={paper_id} question={question[:60]}")

    if not paper_is_indexed(paper_id):
        return {
            "success": False,
            "error": "Paper not indexed",
        }

    try:
        # 1. Embed question
        question_embedding = embed_text(question)

        # 2. Vector search
        candidates = search_chunks(
            paper_id=paper_id,
            query_embedding=question_embedding,
            n_results=RETRIEVAL_CANDIDATES,
        )

        if not candidates:
            return {
                "success": False,
                "error": "No relevant chunks found",
            }

        # 3. Rerank
        top_chunks = rerank_chunks(
            question=question,
            chunks=candidates,
            top_k=TOP_K_AFTER_RERANK,
        )

        # 4. Build prompt
        prompt = build_answer_prompt(question, top_chunks)

        # 5. LLM call
        llm = ChatGroq(
            model="llama-3.3-70b-versatile",
            temperature=0.1,
            max_tokens=1024,
        )

        response = llm.invoke([
            SystemMessage(content=ANSWER_SYSTEM_PROMPT),
            HumanMessage(content=prompt),
        ])

        content = response.content

        if isinstance(content, str):
            answer = content.strip()

        elif isinstance(content, list):
            parts = []

            for item in content:
                if isinstance(item, str):
                    parts.append(item)

                elif isinstance(item, dict) and "text" in item:
                    parts.append(str(item["text"]))

            answer = "\n".join(parts).strip()

        else:
            answer = str(content).strip()

        valid_locations = []
        for chunk in top_chunks:
            valid_locations.append({
                "page_start": chunk.get("page_start", 0),
                "page_end":   chunk.get("page_end", 0),
                "line_start": chunk.get("line_start", 0),
                "line_end":   chunk.get("line_end", 0),
                "section":    chunk.get("section", "Unknown"),
            })

        logger.info(f"Answer generated successfully for paper {paper_id}")

        return {
            "success":         True,
            "answer":          answer,
            "valid_locations": valid_locations,
            "chunks_used":     len(top_chunks)
        }

    except Exception as e:
        logger.exception("RAG failed")
        return {
            "success": False,
            "error": str(e),
        }