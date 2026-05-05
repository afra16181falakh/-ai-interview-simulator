"""
Sample Test Data
Run this script to seed a test session with sample resume data.
Usage: python seed_test_data.py
"""

import sys, os
sys.path.insert(0, os.path.dirname(__file__))

# Load env vars from .env
from dotenv import load_dotenv
load_dotenv()

from database import init_db, SessionLocal
from models.session_model import InterviewSession, InterviewTurn
import uuid

SAMPLE_RESUME_TEXT = """
Priya Sharma
priya.sharma@email.com | github.com/priyasharma | linkedin.com/in/priyasharma

SKILLS
Python, Machine Learning, TensorFlow, PyTorch, scikit-learn, pandas, NumPy
FastAPI, React, PostgreSQL, Docker, AWS, Git, SQL

EXPERIENCE
Machine Learning Intern — DataCorp Technologies (Jun 2023 – Aug 2023)
- Built a recommendation engine using collaborative filtering, improving CTR by 18%
- Preprocessed 2M+ user records using pandas and automated ETL pipelines with Airflow
- Deployed model as REST API using FastAPI; reduced inference latency by 35%

Software Developer Intern — Infosys (Dec 2022 – Feb 2023)
- Developed RESTful APIs for inventory management system serving 10K+ daily users
- Wrote unit tests achieving 85% code coverage

PROJECTS
Resume Classifier (2024)
- NLP classifier to categorize resumes into 20 job roles using BERT fine-tuning
- Tech: Python, HuggingFace Transformers, FastAPI, React, PostgreSQL
- Achieved 91% classification accuracy on 5K resume dataset

Stock Price Predictor
- LSTM-based time series model for S&P 500 prediction
- Tech: Python, TensorFlow, pandas, matplotlib
- Deployed on AWS EC2 with daily retraining cron job

EDUCATION
B.Tech Computer Science Engineering — VIT University (2020–2024) · CGPA: 8.9/10
"""

SAMPLE_PARSED_DATA = {
    "name": "Priya Sharma",
    "summary": "Final-year CS student with ML internship experience, strong in Python, NLP, and full-stack development.",
    "skills": ["Python", "Machine Learning", "TensorFlow", "PyTorch", "scikit-learn", "pandas",
               "NumPy", "FastAPI", "React", "PostgreSQL", "Docker", "AWS", "SQL"],
    "experience": [
        {
            "title": "Machine Learning Intern",
            "company": "DataCorp Technologies",
            "duration": "Jun 2023 – Aug 2023",
            "description": "Built recommendation engine, deployed ML models as REST APIs"
        },
        {
            "title": "Software Developer Intern",
            "company": "Infosys",
            "duration": "Dec 2022 – Feb 2023",
            "description": "Developed REST APIs for inventory system serving 10K+ daily users"
        }
    ],
    "education": [
        {
            "degree": "B.Tech Computer Science Engineering",
            "institution": "VIT University",
            "year": "2024"
        }
    ],
    "projects": [
        {
            "name": "Resume Classifier",
            "description": "BERT-based NLP classifier for resume categorization",
            "tech_stack": ["Python", "HuggingFace", "FastAPI", "React", "PostgreSQL"]
        },
        {
            "name": "Stock Price Predictor",
            "description": "LSTM time series model for S&P 500 prediction",
            "tech_stack": ["Python", "TensorFlow", "pandas"]
        }
    ]
}


def seed():
    init_db()
    db = SessionLocal()

    session = InterviewSession(
        id=str(uuid.uuid4()),
        candidate_name="Priya Sharma",
        target_role="Machine Learning Engineer",
        difficulty="medium",
        resume_text=SAMPLE_RESUME_TEXT,
        parsed_data=SAMPLE_PARSED_DATA,
        status="active",
    )
    db.add(session)
    db.commit()
    db.refresh(session)

    print(f"\n✅ Test session created!")
    print(f"   Session ID: {session.id}")
    print(f"   Role: {session.target_role}")
    print(f"\nNext steps:")
    print(f"   1. POST /api/interview/{session.id}/start   — generate questions")
    print(f"   2. GET  /api/interview/{session.id}/next    — get first question")
    print(f"   3. POST /api/interview/{session.id}/answer/{{turn_id}}  — submit answer")
    print(f"\nOr open the frontend at http://localhost:3000 and upload a resume.")
    db.close()


if __name__ == "__main__":
    seed()
