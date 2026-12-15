import os
import tempfile
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import HTMLResponse, PlainTextResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from openai import OpenAI
from starlette.requests import Request

from . import db
from .agents import MeetingMindAgents

load_dotenv()
app = FastAPI(title="MeetingMind API", version="1.0.0")
templates = Jinja2Templates(directory=str(Path(__file__).parent / "templates"))
agents = MeetingMindAgents()


@app.on_event("startup")
def startup():
    # Also retained for local ASGI servers. Database operations initialise
    # lazily inside db.py so serverless requests do not rely on this hook.
    db.init_db()


@app.get("/", response_class=HTMLResponse)
def home(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="index.html",
        context={"request": request, "meetings": db.list_meetings()},
    )


@app.post("/analyze")
def analyze(title: str = Form(...), transcript: str = Form(...)):
    clean_title = title.strip()
    clean_transcript = transcript.strip()
    if not clean_title:
        raise HTTPException(status_code=400, detail="Meeting title is required.")
    if not clean_transcript:
        raise HTTPException(status_code=400, detail="Transcript cannot be empty.")
    result = agents.run(clean_transcript)
    if result.get("errors"):
        raise HTTPException(status_code=400, detail="; ".join(result["errors"]))
    meeting_id = db.save_meeting(clean_title, clean_transcript, result)
    return RedirectResponse(f"/meetings/{meeting_id}", status_code=303)


@app.post("/transcribe")
async def transcribe(file: UploadFile = File(...)):
    if not os.getenv("OPENAI_API_KEY"):
        raise HTTPException(
            status_code=503,
            detail="Set OPENAI_API_KEY to enable audio transcription. You can paste a transcript instead.",
        )
    suffix = Path(file.filename or "meeting_audio.mp3").suffix or ".mp3"
    temp_path = None
    try:
        with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as temp_file:
            temp_file.write(await file.read())
            temp_path = temp_file.name
        client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
        with open(temp_path, "rb") as audio:
            response = client.audio.transcriptions.create(model="whisper-1", file=audio)
        return {"transcript": response.text}
    except Exception as exc:
        raise HTTPException(status_code=502, detail=f"Transcription failed: {exc}") from exc
    finally:
        if temp_path and os.path.exists(temp_path):
            os.unlink(temp_path)


@app.get("/meetings/{meeting_id}", response_class=HTMLResponse)
def meeting_detail(request: Request, meeting_id: int):
    meeting = db.get_meeting(meeting_id)
    if meeting is None:
        raise HTTPException(status_code=404, detail="Meeting not found.")
    return templates.TemplateResponse(
        request=request,
        name="meeting.html",
        context={"request": request, "meeting": meeting},
    )


@app.post("/meetings/{meeting_id}/approve")
def approve(meeting_id: int):
    if not db.approve_meeting(meeting_id):
        raise HTTPException(status_code=404, detail="Meeting not found.")
    return RedirectResponse(f"/meetings/{meeting_id}", status_code=303)


@app.get("/meetings/{meeting_id}/export")
def export(meeting_id: int):
    meeting = db.get_meeting(meeting_id)
    if meeting is None:
        raise HTTPException(status_code=404, detail="Meeting not found.")
    result = meeting["result"]
    lines = [
        f"# {meeting['title']}",
        f"Created: {meeting['created_at']}",
        "",
        "## Summary",
        result.get("summary", ""),
        "",
        "## Decisions",
    ]
    for item in result.get("decisions", []):
        lines.append(f"- {item.get('decision')} (Evidence: {item.get('evidence')})")
    lines.extend(["", "## Action items"])
    for item in result.get("actions", []):
        lines.append(
            f"- {item.get('task')} | Owner: {item.get('owner')} | "
            f"Deadline: {item.get('deadline')} | Evidence: {item.get('evidence')}"
        )
    lines.extend(["", "## Follow-up email", result.get("follow_up_email", "")])
    lines.extend(["", "## Verification", str(result.get("verification", {}))])
    lines.append("Human approval: " + ("Approved" if meeting["approved"] else "Pending"))
    return PlainTextResponse(
        "\n".join(lines),
        headers={"Content-Disposition": f'attachment; filename="meetingmind_{meeting_id}.md"'},
    )


@app.get("/health")
def health():
    return {"status": "ok", "service": "MeetingMind API"}
