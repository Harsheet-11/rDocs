from typing import Annotated
from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from pathlib import Path
import logging
import uuid
import os
from contextlib import asynccontextmanager

from app.services.pdf_parser import parse_pdf
from app.services.graph import run_pipeline  # UPDATED

from app.database.sqlite_db import (
    initialize_database,
    create_paper,
    update_paper_status,
    save_lines,
    save_results,  # UPDATED to include implementation
    get_paper,
    get_paper_lines,
    get_paper_results,
    get_paper_implementation,  # NEW
)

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

# Health Check API
@app.get("/api/health")
async def health_check():
    return {"status": "ok", "message": "Server is running"}


# Upload PDF API

@app.post("/api/upload")
async def upload_pdf(file: UploadFile = File(...)):
    logger.info(f"Upload request: {file.filename}")

    # Check filename exists
    
    if not file.filename:
        raise HTTPException(status_code=400, detail="Filename is missing")

    # Allow only PDF files
    
    if not file.filename.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Only PDF files accepted")

    # Validate content type
    
    if file.content_type and file.content_type != "application/pdf":
        raise HTTPException(status_code=400, detail=f"Invalid file type: {file.content_type}")

    unique_id = str(uuid.uuid4())
    unique_filename = f"{unique_id}.pdf"
    file_path = UPLOAD_DIR / unique_filename

    try:
        content = await file.read()
        max_size = 50 * 1024 * 1024  # 50MB
        if len(content) > max_size:
            raise HTTPException(status_code=400, detail="File too large. Maximum 50MB.")

        with open(file_path, "wb") as f:
            f.write(content)

        parse_result = parse_pdf(str(file_path))
        if not parse_result["success"]:
            raise HTTPException(status_code=400, detail=parse_result["error"])

        paper_id = create_paper(file.filename)
        save_lines(paper_id, parse_result["lines"])
        update_paper_status(
            paper_id,
            "parsed",
            total_pages=parse_result["total_pages"],
            total_lines=parse_result["total_lines"]
        )

        logger.info(f"Paper {paper_id} parsed and saved successfully")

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
        raise HTTPException(status_code=500, detail="Server error while processing PDF")

# Analyze Paper API

@app.post("/api/analyze/{paper_id}")
async def analyze_paper_endpoint(paper_id: int):
    
    logger.info(f"Analysis requested for paper {paper_id}")
    
    # Verify paper exists
    paper = get_paper(paper_id)
    if not paper:
        raise HTTPException(
            status_code=404,
            detail=f"Paper {paper_id} not found"
        )
    
    # Check cached results
    existing_claims = get_paper_results(paper_id)
    existing_impl   = get_paper_implementation(paper_id)
    
    # Return cache if already analyzed
    if existing_claims is not None and len(existing_claims) > 0:
        
        logger.info(
            f"Paper {paper_id}: returning cached results "
            f"({len(existing_claims)} claims)"
        )
        return {
            "success":         True,
            "paper_id":        paper_id,
            "total_claims":    len(existing_claims),
            "verified_claims": sum(
                1 for c in existing_claims
                if c.get("verification_status") == "verified"
            ),
            "claims":          existing_claims,
            "implementation":  existing_impl or {},
            "cached":          True
        }
    
    # If cache has 0 claims or is empty — run the pipeline again
    # 0 claims could mean the pipeline crashed or the paper had no claims
    if existing_claims is not None and len(existing_claims) == 0:
        logger.info(
            f"Paper {paper_id}: cache has 0 claims — re-running pipeline"
        )
    
    # Get lines
    lines = get_paper_lines(paper_id)
    if not lines:
        raise HTTPException(
            status_code=400,
            detail="No lines found for this paper. Try uploading again."
        )
    
    # Run LangGraph pipeline
    logger.info(f"Running LangGraph pipeline for paper {paper_id}")
    
    result = run_pipeline(lines, paper_id)
    
    if not result["success"]:
        error_msg = result.get("error", "Unknown error")
        
        # Check if it is a rate limit error
        if "rate_limit" in error_msg.lower() or "429" in error_msg:
            raise HTTPException(
                status_code=429,
                detail="AI rate limit reached. Please wait 1-2 hours and try again. "
                       "This is a Groq free tier limit (100k tokens per day)."
            )
        
        raise HTTPException(
            status_code=500,
            detail=f"Analysis failed: {error_msg}"
        )
    
    if result["total_claims"] == 0:
        # Check if errors mention rate limiting
        errors = result.get("errors", [])
        rate_limited = any(
            "429" in str(e) or "rate_limit" in str(e).lower() 
            for e in errors
        )
        
        if rate_limited:
            raise HTTPException(
                status_code=429,
                detail="AI rate limit reached during analysis. "
                       "Please wait 1-2 hours and try again."
            )
    
    return {
        "success":         True,
        "paper_id":        paper_id,
        "total_claims":    result["total_claims"],
        "verified_claims": result.get("verified_claims", 0),
        "claims":          result["claims"],
        "implementation":  result.get("implementation", {}),
        "cached":          False
    }

# Get Paper Data API

@app.get("/api/paper/{paper_id}")
async def get_paper_data(paper_id: int):
    paper = get_paper(paper_id)
    if not paper:
        raise HTTPException(status_code=404, detail="Paper not found")
    
    lines = get_paper_lines(paper_id)
    claims = get_paper_results(paper_id)
    
    return {
        "paper": paper,
        "lines": lines,
        "claims": claims 
    }