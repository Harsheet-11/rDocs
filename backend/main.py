from typing import Annotated
from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from pathlib import Path
import logging
import uuid
import os
from contextlib import asynccontextmanager
from starlette.concurrency import run_in_threadpool

from app.services.pdf_parser import parse_pdf
from app.services.graph import run_pipeline
from app.services.rag_service import index_paper, answer_question
from app.services.vector_store import paper_is_indexed  

from app.database.sqlite_db import (
    initialize_database,
    create_paper,
    update_paper_status,
    save_lines,
    save_results,  
    get_paper,
    get_paper_lines,
    get_paper_results,
    get_paper_implementation,
)

from dotenv import load_dotenv
load_dotenv()

logger = logging.getLogger(__name__)

origins = [
    "http://127.0.0.1:3000",
    "http://localhost:3000",
]

@asynccontextmanager
async def lifespan(app: FastAPI):
    initialize_database()
    yield

app = FastAPI(lifespan=lifespan)

# ─────────────────────────────────────────────────────────────────────────────
# CORS MIDDLEWARE — must be added BEFORE any routes
# ─────────────────────────────────────────────────────────────────────────────
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["*"],
    expose_headers=["*"],  # Important for binary responses like PDFs
    max_age=3600,
)

UPLOAD_DIR = Path(__file__).parent / "uploads"
UPLOAD_DIR.mkdir(exist_ok=True)


@app.get("/api/health")
async def health_check():
    return {"status": "ok"}


@app.post("/api/upload")
async def upload_pdf(file: UploadFile = File(...)):
    if not file.filename:
        raise HTTPException(status_code=400, detail="Filename missing")

    if not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF allowed")

    if file.content_type and file.content_type != "application/pdf":
        raise HTTPException(status_code=400, detail="Invalid file type")

    unique_id = str(uuid.uuid4())
    stored_filename = f"{unique_id}.pdf"
    file_path = UPLOAD_DIR / stored_filename

    try:
        content = await file.read()

        if len(content) > 50 * 1024 * 1024:
            raise HTTPException(status_code=400, detail="File too large")

        with open(file_path, "wb") as f:
            f.write(content)

        parse_result = parse_pdf(str(file_path))

        if not parse_result["success"]:
            file_path.unlink(missing_ok=True)
            raise HTTPException(status_code=400, detail=parse_result["error"])

        paper_id = create_paper(file.filename, str(file_path))

        save_lines(paper_id, parse_result["lines"])

        update_paper_status(
            paper_id,
            "parsed",
            total_pages=parse_result["total_pages"],
            total_lines=parse_result["total_lines"]
        )

        return {
            "success": True,
            "paper_id": paper_id,
            "file_id": unique_id,
            "filename": file.filename,
            "total_pages": parse_result["total_pages"],
            "total_lines": parse_result["total_lines"],
            "lines": parse_result["lines"]
        }

    except HTTPException:
        raise
    except Exception:
        file_path.unlink(missing_ok=True)
        raise HTTPException(status_code=500, detail="Upload failed")


@app.post("/api/analyze/{paper_id}")
async def analyze_paper_endpoint(paper_id: int):

    paper = get_paper(paper_id)
    if not paper:
        raise HTTPException(status_code=404, detail="Paper not found")

    existing_claims = get_paper_results(paper_id)
    existing_impl = get_paper_implementation(paper_id)

    if existing_claims is not None and len(existing_claims) > 0:
        return {
            "success": True,
            "paper_id": paper_id,
            "total_claims": len(existing_claims),
            "verified_claims": sum(
                1 for c in existing_claims
                if c.get("verification_status") == "verified"
            ),
            "claims": existing_claims,
            "implementation": existing_impl or {},
            "cached": True
        }

    lines = get_paper_lines(paper_id)
    if not lines:
        raise HTTPException(status_code=400, detail="No lines found")

    result = run_pipeline(lines, paper_id)

    if not result["success"]:
        raise HTTPException(status_code=500, detail=result.get("error"))

    return {
        "success": True,
        "paper_id": paper_id,
        "total_claims": result["total_claims"],
        "verified_claims": result.get("verified_claims", 0),
        "claims": result["claims"],
        "implementation": result.get("implementation", {}),
        "cached": False
    }


@app.get("/api/paper/{paper_id}")
async def get_paper_data(paper_id: int):
    paper = get_paper(paper_id)
    if not paper:
        raise HTTPException(status_code=404, detail="Paper not found")

    return {
        "paper": paper,
        "lines": get_paper_lines(paper_id),
        "claims": get_paper_results(paper_id)
    }


@app.post("/api/index/{paper_id}")
async def index_paper_endpoint(paper_id: int):

    paper = get_paper(paper_id)
    if not paper:
        raise HTTPException(status_code=404, detail="Paper not found")

    lines = get_paper_lines(paper_id)
    if not lines:
        raise HTTPException(status_code=400, detail="No lines found")

    result = await run_in_threadpool(index_paper, paper_id, lines)

    if not result["success"]:
        raise HTTPException(status_code=500, detail=result.get("error"))

    return result


@app.post("/api/chat/{paper_id}")
async def chat_endpoint(paper_id: int, body: dict):

    question = body.get("question", "").strip()

    if not question:
        raise HTTPException(status_code=400, detail="Empty question")

    if len(question) > 500:
        raise HTTPException(status_code=400, detail="Too long")

    paper = get_paper(paper_id)
    if not paper:
        raise HTTPException(status_code=404, detail="Paper not found")

    result = await run_in_threadpool(answer_question, paper_id, question)

    if not result["success"]:
        raise HTTPException(status_code=500, detail=result.get("error"))

    return result


@app.get("/api/index-status/{paper_id}")
async def index_status_endpoint(paper_id: int):

    paper = get_paper(paper_id)
    if not paper:
        raise HTTPException(status_code=404, detail="Paper not found")

    return {
        "paper_id": paper_id,
        "indexed": paper_is_indexed(paper_id),
    }
    

@app.get("/api/pdf/{paper_id}")
async def serve_pdf(paper_id: int):
    """Serves the original PDF file so react-pdf can render it in the browser."""
    paper = get_paper(paper_id)
    if not paper:
        raise HTTPException(status_code=404, detail="Paper not found")

    file_path = paper.get("file_path")

    if not file_path:
        raise HTTPException(
            status_code=404,
            detail="No file_path stored for this paper. Re-upload the PDF."
        )

    if not Path(file_path).exists():
        raise HTTPException(
            status_code=404,
            detail=f"PDF file not found at {file_path}. The file may have been deleted."
        )

    return FileResponse(
        path=file_path,
        media_type="application/pdf",
        filename=paper.get("filename", "paper.pdf"),
        headers={
            "Content-Disposition": f'inline; filename="{paper.get("filename", "paper.pdf")}"',
            # Belt-and-suspenders: explicitly set CORS headers for FileResponse
            "Access-Control-Allow-Origin": "http://localhost:3000",
            "Access-Control-Allow-Credentials": "true",
        }
    )