"""
Pydantic schemas — used for request body validation and response serialization.
Keep these separate from ORM models (clean architecture).
"""

from pydantic import BaseModel, Field
from typing import Optional, List, Any
from datetime import datetime


# ── Resume ────────────────────────────────────────────────────────────────────

class ParsedResume(BaseModel):
    """Structured data extracted from resume text"""
    name: Optional[str] = None
    skills: List[str] = []
    experience: List[dict] = []       # [{title, company, duration, description}]
    education: List[dict] = []        # [{degree, institution, year}]
    projects: List[dict] = []         # [{name, description, tech_stack}]
    summary: Optional[str] = None


# ── Session ───────────────────────────────────────────────────────────────────

class SessionCreate(BaseModel):
    target_role: str = Field(..., example="Machine Learning Engineer")
    difficulty: str = Field(default="medium", example="medium")
    candidate_name: Optional[str] = None


class SessionResponse(BaseModel):
    id: str
    candidate_name: Optional[str]
    target_role: str
    difficulty: str
    status: str
    parsed_data: Optional[Any]
    created_at: datetime

    class Config:
        from_attributes = True


# ── Interview Turn ────────────────────────────────────────────────────────────

class QuestionResponse(BaseModel):
    turn_id: str
    question: str
    question_type: str       # hr | technical
    turn_index: int


class AnswerSubmit(BaseModel):
    answer: str = Field(..., min_length=1, example="I have 3 years of experience with Python...")


# ── Feedback ──────────────────────────────────────────────────────────────────

class FeedbackResponse(BaseModel):
    turn_id: str
    relevance_score: float
    clarity_score: float
    confidence_score: float
    overall_score: float
    feedback_text: str
    sample_answer: str


# ── Summary Dashboard ─────────────────────────────────────────────────────────

class TurnSummary(BaseModel):
    question: str
    question_type: str
    answer: Optional[str]
    overall_score: Optional[float]
    feedback_text: Optional[str]

    class Config:
        from_attributes = True


class SessionSummary(BaseModel):
    session_id: str
    candidate_name: Optional[str]
    target_role: str
    total_score: Optional[float]
    strengths: Optional[List[str]]
    weaknesses: Optional[List[str]]
    suggested_topics: Optional[List[str]]
    turns: List[TurnSummary]
    status: str
