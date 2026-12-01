# AI Interviewer

An AI-powered mock interview platform that analyzes a candidate's resume and target job description, conducts personalized interviews, evaluates answers, and generates a job-readiness scorecard using LLMs, RAG, and function calling.

## Modules

- Resume Parser: Extracts structured information from uploaded PDF resumes.
- Job Description Analyzer: Identifies required skills and qualifications.
- Embedding Module: Converts job description chunks into vector embeddings.
- RAG Retrieval Module: Retrieves relevant job requirements using pgvector similarity search.
- Question Generator: Generates personalized interview questions using Gemini.
- Interview Engine: Manages the question-by-question interview flow.
- avatar.py: Creates and manages a Beyond Presence AI interviewer.
- Answer Evaluator: Scores answers using a consistent evaluation rubric.
- Function Calling Module: Converts evaluation results into structured function arguments.
- Database Module: Stores interview questions, answers, scores, and skill gaps.
- Scorecard Module: Calculates and displays interview performance and job-readiness insights.

## Tech stack

| Layer | Technology |
| --- | --- |
| Programming Language | Python |
| Backend API | FastAPI |
| Frontend / UI | Streamlit |
| AI Avatar Interview | Beyond Presence (free plan) |
| LLM | Google Gemini API (free tier) |
| Embeddings | Gemini Embedding API (free tier, subject to availability) |
| AI Integration | Gemini Function Calling |
| RAG Framework | Direct Python implementation |
| Vector Database | Neon PostgreSQL + pgvector |
| PDF Parsing | pypdf |
| Database Access | psycopg (plain SQL) |
| Data Validation | Pydantic |
| Code Repository | GitHub |
| Deployment | Streamlit Community Cloud |

## Setup

1. Create a virtual environment and install packages with `pip install -r requirements.txt`.
2. Copy `.env.example` to `.env` and add the required keys. Get a free Beyond Presence key from bey.studio and set `BEY_API_KEY`.
3. Run the app with `streamlit run app.py`.

## Deploy for free

1. Push the project to GitHub.
2. Open [share.streamlit.io](https://share.streamlit.io) and select **New app**.
3. Pick the repository, choose the `main` branch, and set the main file to `app.py`.
4. Open **Advanced settings → Secrets** and paste `GROQ_API_KEY`, `DATABASE_URL`, and `BEY_API_KEY` from `.streamlit/secrets.toml.example`.
5. Select **Deploy**.

For Neon, create a project, run `CREATE EXTENSION IF NOT EXISTS vector;`, then copy the connection string into `DATABASE_URL`.
