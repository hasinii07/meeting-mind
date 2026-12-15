# MeetingMind — Meeting-to-Action Agent Team

**Student:** Hasini S  
**USN:** 24UG00208  
**Catalogue project:** #7

MeetingMind converts meeting transcripts into a summary, explicit decisions, action items, a follow-up email draft and a verification report. Results remain pending until a human reviewer approves them.

## Technology
- Python 3.12
- FastAPI
- LangGraph
- OpenAI API (optional, required for model-backed extraction and audio transcription)
- Jinja2
- SQLite for the demonstration prototype
- Vercel Python Functions

## Run locally (Windows PowerShell)
```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
# Add OPENAI_API_KEY to .env for model-backed extraction
uvicorn app.main:app --reload
```
Open http://127.0.0.1:8000.

Without `OPENAI_API_KEY`, the application uses a limited fallback: it returns an excerpt-style summary, leaves AI-extracted decisions and action items empty, and supplies a generic follow-up draft. This is not equivalent to model-backed meeting understanding.

## Seven-agent workflow
1. **Supervisor** — validates and coordinates the request.
2. **Transcription specialist** — normalises transcript text; the separate transcription endpoint handles audio-to-text.
3. **Summary agent** — produces a concise meeting summary.
4. **Decision agent** — extracts explicit decisions with evidence.
5. **Action agent** — extracts tasks, owners and deadlines only when supported by the transcript.
6. **Follow-up agent** — drafts an email; it does not send the email.
7. **Verification agent** — checks evidence fields and flags the need for human review.

LangGraph orchestrates these cooperating software nodes. They are not seven independent autonomous LLMs.

## Endpoints
- `GET /` — dashboard
- `GET /health` — health check
- `POST /analyze` — analyse a pasted transcript
- `POST /transcribe` — audio transcription (requires `OPENAI_API_KEY`)
- `GET /meetings/{id}` — review meeting output
- `POST /meetings/{id}/approve` — record human approval
- `GET /meetings/{id}/export` — download a Markdown report

## Vercel deployment
Vercel discovers the FastAPI ASGI application through `api/index.py`. The project pins the Python runtime in `.python-version`. Add `OPENAI_API_KEY` and optionally `OPENAI_MODEL` in Vercel Project Settings → Environment Variables to enable model-backed extraction and audio transcription. Never commit secrets.

**Deployment note:** The current Vercel deployment was created directly from source files. The GitHub repository is not yet connected to Vercel's Git integration, so later GitHub pushes will not automatically redeploy until that integration is authorised and connected.

## Data persistence
The Vercel demo writes SQLite data to temporary `/tmp` storage. It is not durable and is not suitable for multi-user production use. For persistent deployment, use managed PostgreSQL and implement authentication, access control, privacy/retention policies and audit logging.

## Safety and limitations
- Human review is required before meeting outputs are acted upon.
- Jira/Planner task creation and automatic email sending are not implemented.
- The current dashboard accepts pasted transcripts. Audio transcription is available through an API endpoint.
- Owners and deadlines must not be inferred where the transcript does not state them.
- Do not upload confidential meeting content without organisational permission and required consent.
