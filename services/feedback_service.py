"""
Feedback Service
Evaluates candidate answers using LLM + NLP heuristics.
Returns structured scores and improvement suggestions.
"""

import re
import json
import logging
from typing import Optional

from services.llm_service import call_llm

logger = logging.getLogger(__name__)


# ── Prompt Template ───────────────────────────────────────────────────────────

FEEDBACK_PROMPT = """You are an expert interview coach evaluating a candidate's answer.

Interview Context:
- Role: {target_role}
- Question Type: {question_type} ({question_type_desc})
- Difficulty: {difficulty}

Question Asked:
{question}

Candidate's Answer:
{answer}

Evaluate the answer on these dimensions:

1. RELEVANCE (0-10): Does the answer actually address what was asked?
2. CLARITY (0-10): Is the answer well-structured, easy to follow?
3. CONFIDENCE (0-10): Does the answer demonstrate knowledge and conviction?
   - Look for: specific examples, numbers/metrics, STAR method, concrete claims
   - Deduct for: vague language ("I think", "maybe", "kind of"), rambling, lack of examples

Provide:
- Detailed feedback explaining the scores
- 3 specific improvement tips
- A sample strong answer that would score 9-10

Return ONLY valid JSON (no markdown):
{{
  "relevance_score": 7.5,
  "clarity_score": 8.0,
  "confidence_score": 6.5,
  "overall_score": 7.3,
  "feedback_text": "Your answer addressed the question but lacked specific metrics...",
  "improvement_tips": [
    "Use the STAR method: Situation → Task → Action → Result",
    "Add specific numbers or outcomes (e.g., 'reduced latency by 40%')",
    "Start with a direct answer before diving into context"
  ],
  "sample_answer": "In my previous role at XYZ, I faced a situation where..."
}}"""


# ── NLP Confidence Heuristics ─────────────────────────────────────────────────

# Words that suggest lack of confidence — penalize
WEAK_SIGNALS = [
    r"\bi think\b", r"\bmaybe\b", r"\bprobably\b", r"\bkind of\b", r"\bsort of\b",
    r"\bi guess\b", r"\bnot sure\b", r"\bperhaps\b", r"\bbasically\b", r"\bjust\b",
    r"\bi don'?t know\b", r"\bnot really\b",
]

# Words that suggest strong, confident answers — reward
STRONG_SIGNALS = [
    r"\bspecifically\b", r"\bfor example\b", r"\bfor instance\b", r"\bresulted in\b",
    r"\bachieved\b", r"\bimplemented\b", r"\bdelivered\b", r"\bincreased\b",
    r"\breduced\b", r"\bimproved\b", r"\b\d+%\b", r"\b\d+ (years?|months?)\b",
    r"\bI led\b", r"\bI built\b", r"\bI designed\b", r"\bI solved\b",
]


def compute_confidence_heuristic(answer: str) -> float:
    """
    NLP heuristic confidence score based on language patterns.
    Returns a score modifier between -2.0 and +2.0
    """
    answer_lower = answer.lower()
    words = len(answer.split())

    weak_count = sum(1 for p in WEAK_SIGNALS if re.search(p, answer_lower))
    strong_count = sum(1 for p in STRONG_SIGNALS if re.search(p, answer_lower))

    # Length check: very short answers lose points
    length_penalty = -1.5 if words < 30 else (-0.5 if words < 60 else 0)

    # Net modifier: each strong signal +0.3, weak signal -0.4
    modifier = (strong_count * 0.3) - (weak_count * 0.4) + length_penalty
    return round(max(-2.0, min(2.0, modifier)), 2)


# ── Main Evaluation Function ──────────────────────────────────────────────────

def evaluate_answer(
    question: str,
    answer: str,
    question_type: str,
    target_role: str,
    difficulty: str = "medium",
) -> dict:
    """
    Full answer evaluation combining LLM judgment + NLP heuristics.
    
    Args:
        question: The interview question that was asked
        answer: Candidate's response text
        question_type: "hr" or "technical"
        target_role: The job role being interviewed for
        difficulty: easy | medium | hard
    
    Returns:
        Dict with scores, feedback_text, improvement_tips, sample_answer
    """
    # Empty answer guard
    if not answer or len(answer.strip()) < 5:
        return {
            "relevance_score": 0.0,
            "clarity_score": 0.0,
            "confidence_score": 0.0,
            "overall_score": 0.0,
            "feedback_text": "No answer was provided.",
            "improvement_tips": ["Please provide a response to be evaluated."],
            "sample_answer": "",
        }

    question_type_desc = (
        "Behavioral/HR — evaluate soft skills, cultural fit, past experiences"
        if question_type == "hr"
        else "Technical — evaluate domain knowledge, problem-solving, code literacy"
    )

    prompt = FEEDBACK_PROMPT.format(
        target_role=target_role,
        question_type=question_type,
        question_type_desc=question_type_desc,
        difficulty=difficulty,
        question=question,
        answer=answer,
    )

    response = call_llm(
        system="You are an interview coach. Return only valid JSON feedback.",
        user_message=prompt,
        max_tokens=1200,
    )

    # Parse LLM response
    cleaned = re.sub(r"```(?:json)?|```", "", response).strip()
    try:
        feedback = json.loads(cleaned)
    except json.JSONDecodeError:
        logger.error(f"LLM returned non-JSON feedback: {response[:200]}")
        # Fallback minimal feedback
        feedback = {
            "relevance_score": 5.0,
            "clarity_score": 5.0,
            "confidence_score": 5.0,
            "overall_score": 5.0,
            "feedback_text": "Answer received. Focus on providing specific examples.",
            "improvement_tips": [
                "Use the STAR method for behavioral questions",
                "Be more specific with technical details",
                "Include metrics or outcomes where possible",
            ],
            "sample_answer": "A strong answer would include specific examples with measurable outcomes.",
        }

    # Apply NLP confidence heuristic as a modifier to confidence score
    heuristic_modifier = compute_confidence_heuristic(answer)
    raw_confidence = feedback.get("confidence_score", 5.0)
    adjusted_confidence = round(max(0, min(10, raw_confidence + heuristic_modifier)), 1)
    feedback["confidence_score"] = adjusted_confidence

    # Recompute overall as weighted average
    feedback["overall_score"] = round(
        (
            feedback.get("relevance_score", 5) * 0.4
            + feedback.get("clarity_score", 5) * 0.3
            + feedback["confidence_score"] * 0.3
        ),
        1,
    )

    return feedback


# ── Session Summary Generator ─────────────────────────────────────────────────

SUMMARY_PROMPT = """You are an interview performance analyst.

Candidate applied for: {target_role}
Overall average score: {avg_score}/10

Interview Q&A Summary:
{qa_summary}

Provide:
1. Top 3 strengths demonstrated
2. Top 3 weaknesses or areas to improve
3. Top 5 topics to study/practice

Return ONLY valid JSON:
{{
  "strengths": ["strength1", "strength2", "strength3"],
  "weaknesses": ["weakness1", "weakness2", "weakness3"],
  "suggested_topics": ["topic1", "topic2", "topic3", "topic4", "topic5"]
}}"""


def generate_session_summary(turns: list, target_role: str) -> dict:
    """
    Generate overall interview performance summary from all turns.
    
    Args:
        turns: List of InterviewTurn ORM objects
        target_role: Role being interviewed for
    
    Returns:
        Dict with total_score, strengths, weaknesses, suggested_topics
    """
    # Filter answered turns
    answered = [t for t in turns if t.answer and t.overall_score is not None]
    if not answered:
        return {
            "total_score": 0.0,
            "strengths": [],
            "weaknesses": ["No answers submitted"],
            "suggested_topics": [],
        }

    avg_score = round(sum(t.overall_score for t in answered) / len(answered), 1)

    # Build Q&A summary for LLM
    qa_parts = []
    for i, turn in enumerate(answered, 1):
        qa_parts.append(
            f"Q{i} [{turn.question_type.upper()}]: {turn.question}\n"
            f"Score: {turn.overall_score}/10\n"
            f"Feedback: {turn.feedback_text[:200] if turn.feedback_text else 'N/A'}"
        )
    qa_summary = "\n\n".join(qa_parts)

    prompt = SUMMARY_PROMPT.format(
        target_role=target_role,
        avg_score=avg_score,
        qa_summary=qa_summary[:3000],
    )

    response = call_llm(
        system="You are an interview analyst. Return only valid JSON.",
        user_message=prompt,
        max_tokens=600,
    )

    cleaned = re.sub(r"```(?:json)?|```", "", response).strip()
    try:
        summary_data = json.loads(cleaned)
    except json.JSONDecodeError:
        summary_data = {
            "strengths": ["Participated in full interview"],
            "weaknesses": ["Review feedback for each question"],
            "suggested_topics": ["Communication skills", "Technical fundamentals"],
        }

    summary_data["total_score"] = avg_score
    return summary_data
