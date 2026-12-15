from app.agents import MeetingMindAgents


def test_empty_transcript_is_rejected():
    result = MeetingMindAgents().run("   ")
    assert "errors" in result


def test_transcript_returns_expected_sections_without_api_key(monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    workflow = MeetingMindAgents()
    result = workflow.run("The team met to discuss the project timeline.")
    assert "summary" in result
    assert "decisions" in result
    assert "actions" in result
    assert "follow_up_email" in result
    assert "verification" in result
