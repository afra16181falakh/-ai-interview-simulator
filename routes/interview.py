"""
Interview Routes
POST /api/interview/{session_id}/start  — Generate all questions for a session
GET  /api/interview/{session_id}/next   — Get the next unanswered question
POST /api/interview/{session_id}/answer — Submit an answer
"""

import uuid
import logging
from fastapi import APIRouter, HTTPException, Depends
from sqlalchemy.orm import Session

from database import get_db
from models.session_model import InterviewSession, InterviewTurn
from models.schemas import QuestionResponse, AnswerSubmit
from services.question_service import generate_all_questions
from services.feedback_service import evaluate_answer

router = APIRouter()
logger = logging.getLogger(__name__)


@router.post("/{session_id}/start")
def start_interview(session_id: str, db: Session = Depends(get_db)):
    """
    Generate and store all interview questions for a session.
    Must be called once after resume upload, before /next.
    Idempotent: calling again returns existing question count.
    """
    session = db.query(InterviewSession).filter(InterviewSession.id == session_id).first()
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")

    # Idempotency: don't regenerate if questions already exist
    existing_turns = db.query(InterviewTurn).filter(
        InterviewTurn.session_id == session_id
    ).count()
    if existing_turns > 0:
        return {"message": "Interview already started", "total_questions": existing_turns}

    if not session.parsed_data:
        raise HTTPException(
            status_code=400,
            detail="No parsed resume data found. Please upload a resume first."
        )

    # Generate questions based on resume and role
    try:
        questions = generate_all_questions(
            parsed_resume=session.parsed_data,
            target_role=session.target_role,
            difficulty=session.difficulty,
            hr_count=4,
            tech_count=6,
        )
    except Exception as e:
        logger.error(f"Question generation failed: {e}")
        raise HTTPException(status_code=500, detail=f"Failed to generate questions: {str(e)}")

    # Persist all questions as InterviewTurn rows (answer = None initially)
    for idx, q_data in enumerate(questions):
        turn = InterviewTurn(
            id=str(uuid.uuid4()),
            session_id=session_id,
            question_type=q_data["type"],
            question=q_data["question"],
            turn_index=idx,
        )
        db.add(turn)

    db.commit()
    logger.info(f"Session {session_id}: {len(questions)} questions generated")
    return {"message": "Interview started!", "total_questions": len(questions)}


@router.get("/{session_id}/next", response_model=QuestionResponse)
def get_next_question(session_id: str, db: Session = Depends(get_db)):
    """
    Return the next unanswered question for this session.
    Returns 404 if all questions have been answered (interview complete).
    """
    session = db.query(InterviewSession).filter(InterviewSession.id == session_id).first()
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")

    if session.status == "completed":
        raise HTTPException(status_code=400, detail="Interview is already completed")

    # Find first turn without an answer, ordered by turn_index
    next_turn = (
        db.query(InterviewTurn)
        .filter(
            InterviewTurn.session_id == session_id,
            InterviewTurn.answer.is_(None),
        )
        .order_by(InterviewTurn.turn_index)
        .first()
    )

    if not next_turn:
        raise HTTPException(
            status_code=404,
            detail="All questions answered. Call /api/session/{id}/complete to finish."
        )

    return QuestionResponse(
        turn_id=next_turn.id,
        question=next_turn.question,
        question_type=next_turn.question_type,
        turn_index=next_turn.turn_index,
    )


@router.post("/{session_id}/answer/{turn_id}")
def submit_answer(
    session_id: str,
    turn_id: str,
    body: AnswerSubmit,
    db: Session = Depends(get_db),
):
    """
    Submit an answer for a specific turn.
    Immediately evaluates the answer and stores scores + feedback.
    Returns the feedback so the frontend can show it right away.
    """
    session = db.query(InterviewSession).filter(InterviewSession.id == session_id).first()
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")

    turn = db.query(InterviewTurn).filter(
        InterviewTurn.id == turn_id,
        InterviewTurn.session_id == session_id,
    ).first()
    if not turn:
        raise HTTPException(status_code=404, detail="Turn not found")

    if turn.answer is not None:
        raise HTTPException(status_code=400, detail="This question has already been answered")

    # Evaluate answer via LLM + heuristics
    try:
        feedback = evaluate_answer(
            question=turn.question,
            answer=body.answer,
            question_type=turn.question_type,
            target_role=session.target_role,
            difficulty=session.difficulty,
        )
    except Exception as e:
        logger.error(f"Evaluation failed for turn {turn_id}: {e}")
        raise HTTPException(status_code=500, detail=f"Evaluation failed: {str(e)}")

    # Persist answer + feedback to DB
    turn.answer = body.answer
    turn.relevance_score = feedback.get("relevance_score")
    turn.clarity_score = feedback.get("clarity_score")
    turn.confidence_score = feedback.get("confidence_score")
    turn.overall_score = feedback.get("overall_score")
    turn.feedback_text = (
        feedback.get("feedback_text", "")
        + "\n\nTips: " + " | ".join(feedback.get("improvement_tips", []))
    )
    turn.sample_answer = feedback.get("sample_answer")

    db.commit()

    return {
        "turn_id": turn_id,
        "relevance_score": turn.relevance_score,
        "clarity_score": turn.clarity_score,
        "confidence_score": turn.confidence_score,
        "overall_score": turn.overall_score,
        "feedback_text": turn.feedback_text,
        "sample_answer": turn.sample_answer,
        "improvement_tips": feedback.get("improvement_tips", []),
    }


@router.get("/{session_id}/progress")
def get_progress(session_id: str, db: Session = Depends(get_db)):
    """Get current progress: how many questions answered vs total"""
    total = db.query(InterviewTurn).filter(InterviewTurn.session_id == session_id).count()
    answered = db.query(InterviewTurn).filter(
        InterviewTurn.session_id == session_id,
        InterviewTurn.answer.isnot(None),
    ).count()
    return {"total": total, "answered": answered, "remaining": total - answered}
