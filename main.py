"""
AI Interview Simulator - FastAPI Backend
Entry point: sets up app, CORS, routers, and database
"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager

from database import init_db
from routes import resume, interview, feedback, session


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initialize DB tables on startup"""
    init_db()
    yield


app = FastAPI(
    title="AI Interview Simulator",
    description="Simulate HR + Technical interviews using AI based on your resume",
    version="1.0.0",
    lifespan=lifespan,
)

# Allow frontend dev server
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register route modules
app.include_router(resume.router, prefix="/api/resume", tags=["Resume"])
app.include_router(interview.router, prefix="/api/interview", tags=["Interview"])
app.include_router(feedback.router, prefix="/api/feedback", tags=["Feedback"])
app.include_router(session.router, prefix="/api/session", tags=["Session"])


@app.get("/")
def root():
    return {"message": "AI Interview Simulator API is running 🚀"}


@app.get("/health")
def health():
    return {"status": "healthy"}
