from typing import Annotated
from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.responses import JSONResponse
from pathlib import Path
import logging
import uuid
import os

from app.services.pdf_parser import parse_pdf

app = FastAPI()

origins = [
    "http://127.0.0.1:3000",
    "http://localhost:3000",
]

logger = logging.getLogger(__name__)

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

@app.get("/api/health")
async def health_check():
    return {
        "status": "ok",
        "message": "Server is running"
        }
    


@app.post("/api/upload")
async def upload_pdf(file: UploadFile = File(...)):
    
    logger.info(f"Received upload request for file: {file.filename}")
    
    #  VALIDATION 1: Check file extension
    ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "pdf"}
    
    if not file.filename:
        raise HTTPException(
            status_code=400,
            detail="Filename is missing."
        )
        
    extension = file.filename.split(".")[-1].lower()
    
    if extension not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Extension '{extension}' not allowed."
        )

    

    # VALIDATION 2: Check MIME type
    ALLOWED_TYPES = ["application/pdf", "image/png", "image/jpeg"]
    
    if file.content_type not in ALLOWED_TYPES:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid file type: {file.content_type}. Expected application/pdf"
        )
        
    unique_id = str(uuid.uuid4())
    unique_filename = f"{unique_id}.pdf"
    file_path = UPLOAD_DIR / unique_filename
    
    
    try:
        
    # READ FILE CONTENT
       content = await file.read()
       
       MAX_SIZE = 50 * 1024 * 1024
       
    #    VALIDATE FILE SIZE
       if len(content) > MAX_SIZE:
            raise HTTPException(
                status_code=400,
                detail="File too large. Maximum size is 50MB."
            )
            
        # VALIDATE PDF HEADER
       if not content.startswith(b"%PDF"):
            raise HTTPException(
                status_code=400,
                detail="Invalid PDF file."
            )
            
    #    CREATE UNIQUE FILE PATH
       unique_id = str(uuid.uuid4())
       file_path = UPLOAD_DIR / f"{unique_id}.pdf"
       
    #    SAVE FILE
       with open(file_path, "wb") as f:
            f.write(content)

       logger.info(f"Saved uploaded PDF: {file_path}")
       
       result = parse_pdf(str(file_path))
       
       if not result["success"]:
            raise HTTPException(
                status_code=400,
                detail=result["error"]
            )

       logger.info("PDF parsed successfully")
       
       
       return {
            "success": True,
            "file_id": unique_id,
            "filename": file.filename,
            "total_pages": result["total_pages"],
            "total_lines": result["total_lines"],
            "lines": result["lines"]
        }
       
    except HTTPException:
        raise

    except Exception as e:
        logger.exception("Unexpected server error")

        raise HTTPException(
            status_code=500,
            detail="Server error while processing PDF."
        )
        
@app.get("/api/pdf/{file_id}")
async def get_pdf(file_id: str):
    path = f"uploads/{file_id}.pdf"

    print("REQUESTED FILE:", file_id)
    print("LOOKING FOR:", path)
    print("EXISTS:", os.path.exists(path))

    if not os.path.exists(path):
        raise HTTPException(404, "PDF not found")

    return FileResponse(path, media_type="application/pdf")
    
if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "main:app",   # "main" = file name, "app" = the FastAPI instance variable name
        host="0.0.0.0",  # listen on all network interfaces
        port=8000,        # port number
        reload=True       # auto-restart when code changes (development only)
    )