"""
Resume Routes
POST /api/resume/upload — Upload and parse a resume file
"""

from fastapi import APIRouter, UploadFile, File, Form, HTTPException, Depends
from sqlalchemy.orm import Session

from database import get_db
from models.session_model import InterviewSession
from models.schemas import SessionCreate, SessionResponse, ParsedResume
from services.resume_service import extract_text, parse_resume_with_llm
from services.llm_service import get_client

import logging
import uuid

router = APIRouter()
logger = logging.getLogger(__name__)

MAX_FILE_SIZE_MB = 5


@router.post("/upload", response_model=SessionResponse)
async def upload_resume(
    file: UploadFile = File(...),
    target_role: str = Form(...),
    difficulty: str = Form(default="medium"),
    candidate_name: str = Form(default=None),
    db: Session = Depends(get_db),
):
    """
    Upload a resume file and create an interview session.
    
    - Accepts: PDF, DOCX, TXT
    - Extracts text, parses into structured JSON using LLM
    - Creates and returns an InterviewSession record
    """
    # Validate difficulty input
    if difficulty not in ("easy", "medium", "hard"):
        raise HTTPException(status_code=400, detail="difficulty must be easy, medium, or hard")

    # File size guard (5MB max)
    contents = await file.read()
    size_mb = len(contents) / (1024 * 1024)
    if size_mb > MAX_FILE_SIZE_MB:
        raise HTTPException(
            status_code=413,
            detail=f"File too large ({size_mb:.1f}MB). Max allowed: {MAX_FILE_SIZE_MB}MB"
        )

    # Extract raw text from file
    try:
        resume_text = extract_text(contents, file.filename or "resume.pdf")
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))

    if len(resume_text.strip()) < 50:
        raise HTTPException(
            status_code=422,
            detail="Could not extract meaningful text from this file. Try a different format."
        )

    # Parse resume into structured data via LLM
    try:
        parsed_data = parse_resume_with_llm(resume_text, get_client())
    except Exception as e:
        logger.warning(f"LLM parse failed, using fallback: {e}")
        from services.resume_service import fallback_parse
        parsed_data = fallback_parse(resume_text)

    # Auto-detect name if not provided
    if not candidate_name and parsed_data.get("name"):
        candidate_name = parsed_data["name"]

    # Create session record in DB
    session = InterviewSession(
        id=str(uuid.uuid4()),
        candidate_name=candidate_name,
        target_role=target_role,
        difficulty=difficulty,
        resume_text=resume_text[:10000],  # store first 10k chars
        parsed_data=parsed_data,
        status="active",
    )
    db.add(session)
    db.commit()
    db.refresh(session)

    logger.info(f"Resume uploaded for session {session.id} | role={target_role}")
    return session


@router.get("/session/{session_id}/parsed", response_model=ParsedResume)
def get_parsed_resume(session_id: str, db: Session = Depends(get_db)):
    """Get the structured parsed resume data for a session"""
    session = db.query(InterviewSession).filter(InterviewSession.id == session_id).first()
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    return session.parsed_data or {}
