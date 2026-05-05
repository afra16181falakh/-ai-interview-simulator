"""
Feedback Routes
GET /api/feedback/{session_id}/{turn_id} — Retrieve stored feedback for a turn
"""

from fastapi import APIRouter, HTTPException, Depends
from sqlalchemy.orm import Session

from database import get_db
from models.session_model import InterviewTurn, InterviewSession
from models.schemas import FeedbackResponse

router = APIRouter()


@router.get("/{session_id}/{turn_id}", response_model=FeedbackResponse)
def get_turn_feedback(session_id: str, turn_id: str, db: Session = Depends(get_db)):
    """Get the stored feedback/scores for a specific turn"""
    turn = db.query(InterviewTurn).filter(
        InterviewTurn.id == turn_id,
        InterviewTurn.session_id == session_id,
    ).first()

    if not turn:
        raise HTTPException(status_code=404, detail="Turn not found")

    if turn.answer is None:
        raise HTTPException(status_code=400, detail="This question has not been answered yet")

    return FeedbackResponse(
        turn_id=turn.id,
        relevance_score=turn.relevance_score or 0,
        clarity_score=turn.clarity_score or 0,
        confidence_score=turn.confidence_score or 0,
        overall_score=turn.overall_score or 0,
        feedback_text=turn.feedback_text or "",
        sample_answer=turn.sample_answer or "",
    )
