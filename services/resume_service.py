"""
Resume Parsing Service
Handles: PDF/DOCX text extraction → LLM-powered structured JSON parsing
"""

import io
import re
import json
import logging
from typing import Optional

logger = logging.getLogger(__name__)


# ── Text Extraction ───────────────────────────────────────────────────────────

def extract_text_from_pdf(file_bytes: bytes) -> str:
    """Extract raw text from PDF bytes using pdfplumber (better layout handling)"""
    try:
        import pdfplumber
        text_parts = []
        with pdfplumber.open(io.BytesIO(file_bytes)) as pdf:
            for page in pdf.pages:
                page_text = page.extract_text()
                if page_text:
                    text_parts.append(page_text)
        return "\n".join(text_parts)
    except ImportError:
        # Fallback to PyMuPDF if pdfplumber not installed
        import fitz  # PyMuPDF
        doc = fitz.open(stream=file_bytes, filetype="pdf")
        return "\n".join(page.get_text() for page in doc)
    except Exception as e:
        logger.error(f"PDF extraction failed: {e}")
        raise ValueError(f"Could not parse PDF: {e}")


def extract_text_from_docx(file_bytes: bytes) -> str:
    """Extract raw text from DOCX bytes using python-docx"""
    try:
        from docx import Document
        doc = Document(io.BytesIO(file_bytes))
        paragraphs = [p.text for p in doc.paragraphs if p.text.strip()]
        return "\n".join(paragraphs)
    except Exception as e:
        logger.error(f"DOCX extraction failed: {e}")
        raise ValueError(f"Could not parse DOCX: {e}")


def extract_text(file_bytes: bytes, filename: str) -> str:
    """Route to correct extractor based on file extension"""
    filename_lower = filename.lower()
    if filename_lower.endswith(".pdf"):
        return extract_text_from_pdf(file_bytes)
    elif filename_lower.endswith(".docx"):
        return extract_text_from_docx(file_bytes)
    elif filename_lower.endswith(".txt"):
        return file_bytes.decode("utf-8", errors="ignore")
    else:
        raise ValueError(f"Unsupported file type: {filename}. Use PDF, DOCX, or TXT.")


# ── LLM-Powered Structured Parsing ───────────────────────────────────────────

RESUME_PARSE_PROMPT = """You are an expert resume parser. Extract structured information from the resume text below.

Return ONLY a valid JSON object with this exact structure (no markdown, no extra text):
{{
  "name": "Full Name or null",
  "summary": "2-3 sentence professional summary or null",
  "skills": ["skill1", "skill2", ...],
  "experience": [
    {{
      "title": "Job Title",
      "company": "Company Name",
      "duration": "Jan 2022 - Present",
      "description": "Key responsibilities and achievements"
    }}
  ],
  "education": [
    {{
      "degree": "Degree Name",
      "institution": "University Name",
      "year": "2023"
    }}
  ],
  "projects": [
    {{
      "name": "Project Name",
      "description": "What it does",
      "tech_stack": ["Python", "React", ...]
    }}
  ]
}}

Resume Text:
{resume_text}"""


def parse_resume_with_llm(resume_text: str, llm_client) -> dict:
    """
    Use LLM to convert raw resume text into structured JSON.
    llm_client is the initialized Anthropic/OpenAI client.
    """
    from services.llm_service import call_llm

    prompt = RESUME_PARSE_PROMPT.format(resume_text=resume_text[:4000])  # truncate to fit context
    response_text = call_llm(
        system="You are a precise resume parser. Return only valid JSON, nothing else.",
        user_message=prompt,
        max_tokens=1500,
    )

    # Strip markdown code fences if present
    cleaned = re.sub(r"```(?:json)?|```", "", response_text).strip()

    try:
        return json.loads(cleaned)
    except json.JSONDecodeError as e:
        logger.warning(f"LLM returned invalid JSON: {e}. Using fallback parser.")
        return fallback_parse(resume_text)


def fallback_parse(resume_text: str) -> dict:
    """
    Regex-based fallback parser when LLM fails.
    Extracts skills via keyword matching.
    """
    common_skills = [
        "Python", "JavaScript", "TypeScript", "Java", "C++", "React", "Node.js",
        "FastAPI", "Django", "Flask", "SQL", "PostgreSQL", "MongoDB", "Redis",
        "Docker", "Kubernetes", "AWS", "GCP", "Azure", "Machine Learning",
        "Deep Learning", "TensorFlow", "PyTorch", "scikit-learn", "pandas",
        "NumPy", "Git", "REST API", "GraphQL", "Linux", "Bash",
    ]
    found_skills = [s for s in common_skills if s.lower() in resume_text.lower()]

    # Try to find name (first non-empty line heuristic)
    lines = [l.strip() for l in resume_text.split("\n") if l.strip()]
    name = lines[0] if lines else None

    return {
        "name": name,
        "summary": None,
        "skills": found_skills,
        "experience": [],
        "education": [],
        "projects": [],
    }
