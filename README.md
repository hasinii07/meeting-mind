# MeetingMind — Meeting-to-Action Agent Team

**Student:** Hasini S  
**USN:** 24UG00208  
**Catalogue project:** #7

MeetingMind converts meeting transcripts into a summary, explicit decisions, action items, a follow-up email draft and a verification report. It keeps outputs pending until a human reviewer approves them.

## Technology
- Python 3.11, FastAPI, LangGraph, OpenAI API
- Jinja2 web templates
- SQLite for local demonstration storage
- Vercel Python Functions for the web deployment

## Run locally (Windows PowerShell)
```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
# Add OPENAI_API_KEY to .env for model-backed extraction
uvicorn app.main:app --reload
```
Open http://127.0.0.1:8000.

Without OPENAI_API_KEY, a limited deterministic fallback is used: it creates an excerpt-style summary and leaves AI-extracted decisions/actions empty. This is not equivalent to model-based extraction.

## Seven-agent workflow
1. Supervisor — validates and coordinates the request.
2. Transcription specialist — normalises transcript text; the separate transcription endpoint handles audio.
3. Summary agent — produces a concise meeting summary.
4. Decision agent — extracts explicit decisions with evidence.
5. Action agent — extracts tasks, owners and deadlines only when supported by the transcript.
6. Follow-up agent — drafts an email, without sending it.
7. Verification agent — checks evidence fields and requires human review.

LangGraph orchestrates these nodes. They are cooperating software agents; they are not seven independent autonomous LLMs.

## Endpoints
- GET /health — health check
- GET / — dashboard
- POST /analyze — analyse a pasted transcript
- POST /transcribe — audio transcription (requires OPENAI_API_KEY)
- GET /meetings/{id} — review meeting output
- POST /meetings/{id}/approve — record human approval
- GET /meetings/{id}/export — download Markdown report

## Vercel
The Vercel entrypoint is api/index.py and vercel.json routes requests to the FastAPI ASGI app. Add OPENAI_API_KEY and OPENAI_MODEL in Vercel Project Settings → Environment Variables if you want model-backed extraction. Do not commit secrets.

The SQLite database on Vercel is temporary serverless storage and is not a durable multi-user database. For a persistent production deployment, replace it with managed PostgreSQL and add authentication, access control, retention policies and audit logging.

## Safety and limitations
- Human review is required before decisions or actions are used.
- Jira/Planner task creation and automatic email sending are not implemented.
- Audio transcription is exposed through an API endpoint; the simple dashboard currently accepts pasted transcripts.
- Do not upload confidential meeting content without organisational permission and consent.
