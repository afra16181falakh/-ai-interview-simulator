"""
SQLAlchemy ORM models for Interview Sessions, Questions, and Answers
"""

from sqlalchemy import Column, String, Integer, Float, Text, DateTime, ForeignKey, JSON
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
import uuid

from database import Base


def generate_uuid():
    return str(uuid.uuid4())


class InterviewSession(Base):
    """
    Top-level session: links a resume to an ongoing interview.
    One session = one full interview (HR + Technical).
    """
    __tablename__ = "interview_sessions"

    id = Column(String, primary_key=True, default=generate_uuid)
    candidate_name = Column(String, nullable=True)
    target_role = Column(String, nullable=False)
    difficulty = Column(String, default="medium")  # easy | medium | hard
    resume_text = Column(Text, nullable=True)         # raw extracted text
    parsed_data = Column(JSON, nullable=True)          # structured skills/exp JSON

    # Summary filled after interview ends
    total_score = Column(Float, nullable=True)
    strengths = Column(JSON, nullable=True)
    weaknesses = Column(JSON, nullable=True)
    suggested_topics = Column(JSON, nullable=True)
    status = Column(String, default="active")          # active | completed

    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())

    # Relationship: one session → many Q&A turns
    turns = relationship("InterviewTurn", back_populates="session", cascade="all, delete-orphan")


class InterviewTurn(Base):
    """
    A single Q&A exchange within a session.
    Stores question, user answer, AI evaluation, and scores.
    """
    __tablename__ = "interview_turns"

    id = Column(String, primary_key=True, default=generate_uuid)
    session_id = Column(String, ForeignKey("interview_sessions.id"), nullable=False)

    question_type = Column(String)       # hr | technical
    question = Column(Text, nullable=False)
    answer = Column(Text, nullable=True)

    # Feedback fields (populated after evaluation)
    relevance_score = Column(Float, nullable=True)
    clarity_score = Column(Float, nullable=True)
    confidence_score = Column(Float, nullable=True)
    overall_score = Column(Float, nullable=True)
    feedback_text = Column(Text, nullable=True)
    sample_answer = Column(Text, nullable=True)

    turn_index = Column(Integer, default=0)  # question number within session
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    session = relationship("InterviewSession", back_populates="turns")
