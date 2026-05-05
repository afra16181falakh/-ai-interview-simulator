"""
Session Routes
GET  /api/session/{id}          — Get session details
POST /api/session/{id}/complete — Finalize interview, generate summary
GET  /api/session/{id}/summary  — Get dashboard summary
GET  /api/session/             — List all sessions (for history page)
"""

import logging
from fastapi import APIRouter, HTTPException, Depends
from sqlalchemy.orm import Session

from database import get_db
from models.session_model import InterviewSession, InterviewTurn
from models.schemas import SessionResponse, SessionSummary, TurnSummary
from services.feedback_service import generate_session_summary

router = APIRouter()
logger = logging.getLogger(__name__)


@router.get("/", response_model=list[SessionResponse])
def list_sessions(db: Session = Depends(get_db)):
    """List all interview sessions (most recent first)"""
    sessions = db.query(InterviewSession).order_by(
        InterviewSession.created_at.desc()
    ).limit(20).all()
    return sessions


@router.get("/{session_id}", response_model=SessionResponse)
def get_session(session_id: str, db: Session = Depends(get_db)):
    """Get session metadata"""
    session = db.query(InterviewSession).filter(InterviewSession.id == session_id).first()
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    return session


@router.post("/{session_id}/complete")
def complete_interview(session_id: str, db: Session = Depends(get_db)):
    """
    Mark interview as complete and generate the performance summary.
    Saves summary data to the session record.
    Safe to call multiple times (idempotent).
    """
    session = db.query(InterviewSession).filter(InterviewSession.id == session_id).first()
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")

    # Already completed: return existing summary
    if session.status == "completed":
        return {"message": "Already completed", "session_id": session_id}

    turns = db.query(InterviewTurn).filter(
        InterviewTurn.session_id == session_id
    ).order_by(InterviewTurn.turn_index).all()

    try:
        summary = generate_session_summary(turns, session.target_role)
    except Exception as e:
        logger.error(f"Summary generation failed: {e}")
        summary = {
            "total_score": 5.0,
            "strengths": ["Completed the interview"],
            "weaknesses": ["Review individual feedback for details"],
            "suggested_topics": ["Communication", "Technical fundamentals"],
        }

    # Persist summary
    session.status = "completed"
    session.total_score = summary.get("total_score")
    session.strengths = summary.get("strengths", [])
    session.weaknesses = summary.get("weaknesses", [])
    session.suggested_topics = summary.get("suggested_topics", [])

    db.commit()
    logger.info(f"Session {session_id} completed. Score: {session.total_score}")

    return {"message": "Interview completed!", "total_score": session.total_score}


@router.get("/{session_id}/summary", response_model=SessionSummary)
def get_session_summary(session_id: str, db: Session = Depends(get_db)):
    """
    Get the full interview summary dashboard data.
    Includes per-question breakdown + aggregate scores.
    """
    session = db.query(InterviewSession).filter(InterviewSession.id == session_id).first()
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")

    turns = db.query(InterviewTurn).filter(
        InterviewTurn.session_id == session_id
    ).order_by(InterviewTurn.turn_index).all()

    turn_summaries = [
        TurnSummary(
            question=t.question,
            question_type=t.question_type,
            answer=t.answer,
            overall_score=t.overall_score,
            feedback_text=t.feedback_text,
        )
        for t in turns
    ]

    return SessionSummary(
        session_id=session.id,
        candidate_name=session.candidate_name,
        target_role=session.target_role,
        total_score=session.total_score,
        strengths=session.strengths or [],
        weaknesses=session.weaknesses or [],
        suggested_topics=session.suggested_topics or [],
        turns=turn_summaries,
        status=session.status,
    )


@router.delete("/{session_id}")
def delete_session(session_id: str, db: Session = Depends(get_db)):
    """Delete a session and all its turns"""
    session = db.query(InterviewSession).filter(InterviewSession.id == session_id).first()
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    db.delete(session)
    db.commit()
    return {"message": "Session deleted"}
