from typing import TypedDict
import json
import os
import re

from langgraph.graph import StateGraph, END
from openai import OpenAI


class MeetingState(TypedDict, total=False):
    transcript: str
    cleaned_transcript: str
    summary: str
    decisions: list
    actions: list
    follow_up_email: str
    verification: dict
    errors: list


class MeetingMindAgents:
    """Seven cooperating workflow nodes: supervisor + six specialists/verifier."""

    def __init__(self):
        api_key = os.getenv("OPENAI_API_KEY")
        self.client = OpenAI(api_key=api_key) if api_key else None
        self.model = os.getenv("OPENAI_MODEL", "gpt-4o-mini")

    def _ask(self, system: str, user: str) -> str:
        if not self.client:
            return ""
        try:
            response = self.client.chat.completions.create(
                model=self.model,
                temperature=0.1,
                messages=[
                    {"role": "system", "content": system},
                    {"role": "user", "content": user},
                ],
            )
            return response.choices[0].message.content or ""
        except Exception:
            # Keep the workflow available; downstream nodes use conservative fallback output.
            return ""

    def supervisor(self, state: MeetingState):
        transcript = (state.get("transcript") or "").strip()
        if not transcript:
            return {"errors": ["A meeting transcript is required."]}
        return {"cleaned_transcript": re.sub(r"[ \t]+", " ", transcript)}

    def transcription_specialist(self, state: MeetingState):
        return {"cleaned_transcript": state.get("cleaned_transcript", "").replace("\r\n", "\n")}

    def summary_agent(self, state: MeetingState):
        transcript = state.get("cleaned_transcript", "")
        answer = self._ask(
            "Summarise the meeting accurately. Do not invent facts. Use concise paragraphs and key topics.",
            transcript,
        )
        if not answer:
            answer = transcript[:1200] + ("…" if len(transcript) > 1200 else "")
        return {"summary": answer}

    def decision_agent(self, state: MeetingState):
        prompt = """Extract only explicit decisions. Return only a valid JSON array:
[{"decision":"...","evidence":"short supporting phrase"}].
If no explicit decisions, return []. Never infer a decision."""
        raw = self._ask(prompt, state.get("cleaned_transcript", ""))
        try:
            data = json.loads(raw) if raw else []
            if not isinstance(data, list):
                data = []
        except (ValueError, TypeError):
            data = []
        return {"decisions": data}

    def action_agent(self, state: MeetingState):
        prompt = """Extract actionable tasks only. Return only a valid JSON array:
[{"task":"...","owner":"name or Unassigned","deadline":"date/phrase or Not specified","evidence":"supporting phrase"}].
Do not invent owners or deadlines. Return [] if none."""
        raw = self._ask(prompt, state.get("cleaned_transcript", ""))
        try:
            data = json.loads(raw) if raw else []
            if not isinstance(data, list):
                data = []
        except (ValueError, TypeError):
            data = []
        return {"actions": data}

    def followup_agent(self, state: MeetingState):
        payload = json.dumps(
            {
                "summary": state.get("summary", ""),
                "decisions": state.get("decisions", []),
                "actions": state.get("actions", []),
            },
            ensure_ascii=False,
        )
        answer = self._ask(
            "Draft a professional follow-up email using only the supplied information. "
            "Mark missing information as needing confirmation. Do not claim tasks are completed.",
            payload,
        )
        if not answer:
            answer = (
                "Subject: Meeting Follow-up\n\nHello team,\n\n"
                "Thank you for the discussion. Please review the meeting summary, decisions "
                "and action items. Any missing owners or deadlines should be confirmed.\n\nRegards"
            )
        return {"follow_up_email": answer}

    def verifier_agent(self, state: MeetingState):
        issues = []
        for index, item in enumerate(state.get("actions", []), start=1):
            if not item.get("task"):
                issues.append(f"Action {index} has no task description.")
            if not item.get("evidence"):
                issues.append(f"Action {index} has no supporting evidence.")
        for index, item in enumerate(state.get("decisions", []), start=1):
            if not item.get("decision"):
                issues.append(f"Decision {index} has no description.")
            if not item.get("evidence"):
                issues.append(f"Decision {index} has no supporting evidence.")
        return {
            "verification": {
                "passed": not issues,
                "issues": issues,
                "human_review_required": True,
                "note": "AI-generated content must be reviewed before external action.",
            }
        }

    def build_graph(self):
        graph = StateGraph(MeetingState)
        graph.add_node("supervisor", self.supervisor)
        graph.add_node("transcription_specialist", self.transcription_specialist)
        graph.add_node("summary_agent", self.summary_agent)
        graph.add_node("decision_agent", self.decision_agent)
        graph.add_node("action_agent", self.action_agent)
        graph.add_node("followup_agent", self.followup_agent)
        graph.add_node("verifier_agent", self.verifier_agent)
        graph.set_entry_point("supervisor")
        graph.add_edge("supervisor", "transcription_specialist")
        graph.add_edge("transcription_specialist", "summary_agent")
        graph.add_edge("summary_agent", "decision_agent")
        graph.add_edge("decision_agent", "action_agent")
        graph.add_edge("action_agent", "followup_agent")
        graph.add_edge("followup_agent", "verifier_agent")
        graph.add_edge("verifier_agent", END)
        return graph.compile()

    def run(self, transcript: str) -> dict:
        if not transcript or not transcript.strip():
            return {"errors": ["A meeting transcript is required."]}
        return self.build_graph().invoke({"transcript": transcript})
