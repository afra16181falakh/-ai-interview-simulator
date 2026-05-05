**AI Interview Simulator**
An AI-powered web app that simulates real HR and technical interviews based on your resume, and gives instant feedback with scores and improvement tips.

**Features**
* Resume parsing (PDF/DOCX)
* AI-generated personalized interview questions
* HR + Technical interview simulation
* Instant feedback (score + suggestions)
* Performance summary dashboard



**Tech Stack**

* Backend: FastAPI (Python)
* Frontend: React
* AI: Anthropic Claude API
* Database: SQLite / PostgreSQL



**Setup**

**Backend**
* cd backend
* python -m venv venv
* source venv/bin/activate
* pip install -r requirements.txt
* uvicorn main:app --reload

**Frontend**
* cd frontend
* npm install
* npm run dev

**How It Works**

1. Upload your resume
2. AI generates personalized questions
3. Answer in chat interface
4. Get instant feedback + scores
