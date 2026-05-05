"""
Question Generation Service
Generates HR behavioral questions and technical questions tailored to the
candidate's resume data and target role.
"""

import json
import re
import logging
from typing import List, Literal

from services.llm_service import call_llm

logger = logging.getLogger(__name__)

QuestionType = Literal["hr", "technical"]
Difficulty = Literal["easy", "medium", "hard"]


# ── Prompt Templates ──────────────────────────────────────────────────────────

HR_QUESTION_PROMPT = """You are an experienced HR interviewer at a top tech company.

Candidate is applying for: {target_role}
Candidate background summary:
- Skills: {skills}
- Experience: {experience}
- Projects: {projects}

Generate {count} unique behavioral/HR interview questions for this candidate.
Difficulty level: {difficulty}

Rules:
- Questions must be relevant to their actual background
- Use STAR method prompts (Situation, Task, Action, Result)
- Vary question themes: teamwork, conflict, leadership, failure, growth, motivation
- Match difficulty: easy=straightforward, medium=nuanced scenarios, hard=complex leadership/ethical dilemmas

Return ONLY a JSON array of question strings, no markdown, no extra text:
["Question 1?", "Question 2?", ...]"""


TECHNICAL_QUESTION_PROMPT = """You are a senior technical interviewer at a top tech company.

Candidate is applying for: {target_role}
Candidate's technical skills: {skills}
Candidate's projects: {projects}
Experience level inferred from resume: {experience_summary}

Generate {count} technical interview questions based on their ACTUAL skills.
Difficulty: {difficulty}

Rules:
- Focus ONLY on skills they claim to have
- easy: definitions, basic usage, "explain X"
- medium: implementation, debugging, design trade-offs
- hard: system design, optimization, edge cases, complexity analysis
- Include a mix of: coding concepts, system design (for senior), debugging scenarios
- Reference their specific projects where relevant

Return ONLY a JSON array of question strings, no markdown:
["Question 1?", "Question 2?", ...]"""


# ── Generator Functions ───────────────────────────────────────────────────────

def _parse_question_list(response_text: str) -> List[str]:
    """Parse JSON array from LLM response, with fallback line-splitting"""
    cleaned = re.sub(r"```(?:json)?|```", "", response_text).strip()
    try:
        questions = json.loads(cleaned)
        return [q for q in questions if isinstance(q, str) and len(q) > 10]
    except json.JSONDecodeError:
        # Fallback: split by newlines and clean
        lines = [l.strip().lstrip("0123456789.-) ") for l in cleaned.split("\n")]
        return [l for l in lines if len(l) > 15 and "?" in l]


def generate_hr_questions(
    parsed_resume: dict,
    target_role: str,
    difficulty: Difficulty = "medium",
    count: int = 5,
) -> List[str]:
    """
    Generate behavioral HR questions tailored to the candidate's resume.
    
    Args:
        parsed_resume: Structured resume data (from resume_service)
        target_role: Job they're applying for
        difficulty: easy | medium | hard
        count: Number of questions to generate
    
    Returns:
        List of question strings
    """
    skills = ", ".join(parsed_resume.get("skills", [])[:15]) or "General software skills"
    
    # Summarize experience
    exp_items = parsed_resume.get("experience", [])
    experience = "; ".join(
        f"{e.get('title')} at {e.get('company')}" for e in exp_items[:3]
    ) or "No prior experience listed"

    # Summarize projects
    proj_items = parsed_resume.get("projects", [])
    projects = "; ".join(p.get("name", "") for p in proj_items[:3]) or "No projects listed"

    prompt = HR_QUESTION_PROMPT.format(
        target_role=target_role,
        skills=skills,
        experience=experience,
        projects=projects,
        difficulty=difficulty,
        count=count,
    )

    response = call_llm(
        system="You are an HR interviewer. Return ONLY a JSON array of questions.",
        user_message=prompt,
        max_tokens=800,
    )

    questions = _parse_question_list(response)
    logger.info(f"Generated {len(questions)} HR questions for role: {target_role}")
    return questions[:count]  # enforce count cap


def generate_technical_questions(
    parsed_resume: dict,
    target_role: str,
    difficulty: Difficulty = "medium",
    count: int = 5,
) -> List[str]:
    """
    Generate technical questions based on candidate's claimed skills and projects.
    
    Args:
        parsed_resume: Structured resume data
        target_role: Job they're applying for
        difficulty: easy | medium | hard
        count: Number of questions to generate
    
    Returns:
        List of technical question strings
    """
    skills = ", ".join(parsed_resume.get("skills", [])[:20]) or "General programming"

    proj_items = parsed_resume.get("projects", [])
    projects = "; ".join(
        f"{p.get('name')}: {', '.join(p.get('tech_stack', []))}"
        for p in proj_items[:3]
    ) or "No projects listed"

    exp_items = parsed_resume.get("experience", [])
    experience_summary = f"{len(exp_items)} roles" if exp_items else "student/fresher"

    prompt = TECHNICAL_QUESTION_PROMPT.format(
        target_role=target_role,
        skills=skills,
        projects=projects,
        experience_summary=experience_summary,
        difficulty=difficulty,
        count=count,
    )

    response = call_llm(
        system="You are a technical interviewer. Return ONLY a JSON array of questions.",
        user_message=prompt,
        max_tokens=800,
    )

    questions = _parse_question_list(response)
    logger.info(f"Generated {len(questions)} technical questions for role: {target_role}")
    return questions[:count]


def generate_all_questions(
    parsed_resume: dict,
    target_role: str,
    difficulty: Difficulty = "medium",
    hr_count: int = 4,
    tech_count: int = 6,
) -> List[dict]:
    """
    Generate a full interview question set: HR + technical, interleaved naturally.
    Returns a list of {"type": "hr"|"technical", "question": "..."} dicts.
    """
    hr_questions = generate_hr_questions(parsed_resume, target_role, difficulty, hr_count)
    tech_questions = generate_technical_questions(parsed_resume, target_role, difficulty, tech_count)

    # Interleave: start with 2 HR, then alternate
    all_questions = []
    hr_iter = iter(hr_questions)
    tech_iter = iter(tech_questions)

    # Open with 2 HR warmup questions
    for _ in range(min(2, len(hr_questions))):
        q = next(hr_iter, None)
        if q:
            all_questions.append({"type": "hr", "question": q})

    # Then alternate technical and HR
    for tech_q in tech_iter:
        all_questions.append({"type": "technical", "question": tech_q})
        hr_q = next(hr_iter, None)
        if hr_q:
            all_questions.append({"type": "hr", "question": hr_q})

    return all_questions
