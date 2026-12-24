"""The interview preparation step: tolerant question parsing."""

from job_taylor.pipeline import interview


def test_questions_parse_and_fall_back(monkeypatch):
    monkeypatch.setattr(interview, "find_claude_cli", lambda: "claude")
    replies = iter(['```json\n{"questions": [{"question": "Tell me about X — now?", "why": "Y"}]}\n```', "not json"])
    monkeypatch.setattr(interview, "invoke_claude", lambda *a, **k: next(replies))
    qs = interview.ask_questions("msg", None, None)
    assert qs == [{"question": "Tell me about X , now?", "why": "Y"}]
    assert interview.ask_questions("msg", None, None) == []
    assert interview._fallback_questions({"competencies": ["product ownership"]})[0]["question"].startswith("Tell me about")
