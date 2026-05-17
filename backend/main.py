from typing import Annotated
from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.responses import JSONResponse
from pathlib import Path
import logging
import uuid
import os
from contextlib import asynccontextmanager

from app.services.pdf_parser import parse_pdf

from app.database.sqlite_db import (
    initialize_database,
    create_paper,
    update_paper_status,
    save_lines,
    save_results,
    get_paper,
    get_paper_lines,
    get_paper_results
)

from app.services.pdf_parser import parse_pdf
from app.services.analyzer import analyze_paper

from dotenv import load_dotenv
load_dotenv()


origins = [
    "http://127.0.0.1:3000",
    "http://localhost:3000",
]

logger = logging.getLogger(__name__)

@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Server starting up...")
    
    initialize_database()
    
    logger.info("Database ready")

    yield

    logger.info("Server shutting down...")

app = FastAPI(lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


UPLOAD_DIR = Path(__file__).parent / "uploads"
UPLOAD_DIR.mkdir(exist_ok=True)

logger.info(f"Upload directory: {UPLOAD_DIR}")

@app.on_event("startup")
async def startup_event():
    logger.info("Server starting up...")
    initialize_database()
    logger.info("Database ready")

@app.get("/api/health")
async def health_check():
    return {
        "status": "ok",
        "message": "Server is running"
        }
    


@app.post("/api/upload")
async def upload_pdf(file: UploadFile = File(...)):

    logger.info(f"Upload request: {file.filename}")

    # ── VALIDATION ─────────────────────────────────────────────────────────
    if not file.filename:
        raise HTTPException(status_code=400, detail="Filename is missing")

    if not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF files accepted")

    if file.content_type and file.content_type != "application/pdf":
        raise HTTPException(
            status_code=400,
            detail=f"Invalid file type: {file.content_type}"
        )

    # ── PREPARE FILE PATH ──────────────────────────────────────────────────
    unique_id = str(uuid.uuid4())
    unique_filename = f"{unique_id}.pdf"
    file_path = UPLOAD_DIR / unique_filename

    try:
        content = await file.read()

        # ── SIZE VALIDATION ───────────────────────────────────────────────
        max_size = 50 * 1024 * 1024  # 50MB
        if len(content) > max_size:
            raise HTTPException(
                status_code=400,
                detail="File too large. Maximum 50MB."
            )

        # ── SAVE FILE ──────────────────────────────────────────────────────
        with open(file_path, "wb") as f:
            f.write(content)

        # ── PARSE PDF ──────────────────────────────────────────────────────
        parse_result = parse_pdf(str(file_path))

        if not parse_result["success"]:
            raise HTTPException(
                status_code=400,
                detail=parse_result["error"]
            )

        # ── DATABASE SAVE ──────────────────────────────────────────────────
        paper_id = create_paper(file.filename)
        save_lines(paper_id, parse_result["lines"])

        update_paper_status(
            paper_id,
            "parsed",
            total_pages=parse_result["total_pages"],
            total_lines=parse_result["total_lines"]
        )

        logger.info(f"Paper {paper_id} parsed and saved successfully")

        # ── RESPONSE ───────────────────────────────────────────────────────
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

    except Exception as e:
        logger.exception("Unexpected server error during upload")
        raise HTTPException(
            status_code=500,
            detail="Server error while processing PDF"
        )
            
# Triggers AI analysis on a previously uploaded paper           
@app.post("/api/analyze/{paper_id}")
async def analyze_paper_endpoint(paper_id: int):
    
    logger.info(f"Analysis requested for paper {paper_id}")
    
    paper = get_paper(paper_id)
    
    if not paper:
        raise HTTPException(
            status_code=404,  # 404 = Not Found
            detail=f"Paper with id {paper_id} not found"
        )
        
    existing_results = get_paper_results(paper_id)
    if existing_results is not None:
        logger.info(f"Paper {paper_id} already analyzed, returning cached results")
        return {
            "success": True,
            "paper_id": paper_id,
            "total_claims": len(existing_results),
            "claims": existing_results,
            "cached": True  # tell frontend this is from cache
        }
        
    lines = get_paper_lines(paper_id)
    
    if not lines:
        raise HTTPException(
            status_code=400,
            detail=f"No lines found for paper {paper_id}. Upload may have failed."
        )
        
    logger.info(f"Running AI analysis on {len(lines)} lines for paper {paper_id}")
    
    analysis_result = analyze_paper(lines)
    
    if not analysis_result["success"]:
        raise HTTPException(
            status_code=500,
            detail=f"Analysis failed: {analysis_result.get('error', 'Unknown error')}"
        )
        
    save_results(paper_id, analysis_result["claims"])
    update_paper_status(paper_id, "analyzed")
    
    logger.info(f"Analysis complete: {analysis_result['total_claims']} claims for paper {paper_id}")
    
    return {
        "success": True,
        "paper_id": paper_id,
        "total_claims": analysis_result["total_claims"],
        "claims": analysis_result["claims"],
        "cached": False
    }
        
        
        
@app.get("/api/paper/{paper_id}")
async def get_paper_data(paper_id: int):
    
    paper = get_paper(paper_id)
    if not paper:
        raise HTTPException(status_code=404, detail="Paper not found")
    
    lines = get_paper_lines(paper_id)
    claims = get_paper_results(paper_id)
    # claims will be None if paper has not been analyzed yet
    
    return {
        "paper": paper,
        "lines": lines,
        "claims": claims  # None = not analyzed, list = analyzed
    }
    