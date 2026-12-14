"""
Tests for the Claude tool-calling Copilot, using a fake Anthropic client so no
network call or API key is needed.
"""
from types import SimpleNamespace as NS

import anthropic
import pytest

from app.copilot import llm_agent
from app.copilot.llm_agent import answer_with_claude, CopilotLLMUnavailable, TOOLS
from app.copilot.service import ProductCopilotService
from app.core.config import settings
from app.db.session import SessionLocal


def tool_use(id, name, input):
    return NS(type="tool_use", id=id, name=name, input=input)


def reply(stop_reason, *blocks):
    return NS(stop_reason=stop_reason, content=list(blocks), model="claude-opus-5-5")


class FakeClient:
    def __init__(self, responses):
        self._responses = list(responses)
        self.calls = []
        self.beta = NS(messages=NS(create=self._create))

    def _create(self, **kwargs):
        self.calls.append(kwargs)
        return self._responses.pop(0)


@pytest.fixture
def db():
    s = SessionLocal()
    yield s
    s.close()


ANSWER = {
    "direct_answer": "KYC is the biggest leak.",
    "apm_interpretation": "Fix KYC first.",
    "limitations": "Synthetic data.",
    "recommended_next_step": "Open /strategy-lab.",
    "time_period": "All time",
    "sample_size": "All applications",
}


def test_tool_loop_grounds_metrics_in_tool_outputs(db):
    fake = FakeClient([
        reply("tool_use",
              tool_use("t1", "get_funnel_metrics", {"segment": "All"}),
              tool_use("t2", "get_channel_metrics", {})),
        reply("tool_use", tool_use("t3", "submit_answer", ANSWER)),
    ])
    out = answer_with_claude(db, "Where do users drop off?", client=fake)

    assert out["engine"] == "claude"
    assert out["direct_answer"] == ANSWER["direct_answer"]
    assert [t["tool"] for t in out["tool_calls"]] == ["get_funnel_metrics", "get_channel_metrics"]
    assert "overall_conversion_pct" in out["supporting_metrics"]["get_funnel_metrics"]

    # Second request must carry both tool results in ONE user message, after the assistant turn.
    second = fake.calls[1]["messages"]
    assert second[1]["role"] == "assistant"
    results = second[2]["content"]
    assert second[2]["role"] == "user" and [r["tool_use_id"] for r in results] == ["t1", "t2"]

    # Request shape: current model, no forced tool_choice, refusal fallbacks enabled.
    first = fake.calls[0]
    assert first["model"] == settings.COPILOT_MODEL
    assert "tool_choice" not in first
    assert first["fallbacks"] == "default"


def test_unknown_tool_returns_error_result(db):
    fake = FakeClient([
        reply("tool_use", tool_use("t1", "run_sql", {"q": "DROP TABLE loans"})),
        reply("tool_use", tool_use("t2", "submit_answer", ANSWER)),
    ])
    out = answer_with_claude(db, "anything", client=fake)
    err = fake.calls[1]["messages"][2]["content"][0]
    assert err["is_error"] is True
    assert out["tool_calls"] == []


def test_refusal_raises_for_fallback(db):
    fake = FakeClient([reply("refusal")])
    with pytest.raises(CopilotLLMUnavailable):
        answer_with_claude(db, "anything", client=fake)


def test_turn_limit(db):
    loop = [reply("tool_use", tool_use(f"t{i}", "get_channel_metrics", {})) for i in range(llm_agent.MAX_TURNS)]
    with pytest.raises(CopilotLLMUnavailable):
        answer_with_claude(db, "anything", client=FakeClient(loop))


def test_tool_schemas_are_strict():
    for t in TOOLS:
        schema = t["input_schema"]
        assert t["strict"] is True
        assert schema["additionalProperties"] is False
        assert set(schema["required"]) == set(schema["properties"])


def test_service_falls_back_when_claude_fails(db, monkeypatch):
    monkeypatch.setattr(settings, "COPILOT_MODE", "claude")

    def broken(db, query):
        raise CopilotLLMUnavailable("no credentials")
    monkeypatch.setattr(llm_agent, "answer_with_claude", broken)

    out = ProductCopilotService.process_query(db, "Which channels convert worst?")
    assert out["engine"] == "deterministic"
    assert out["intent"] == "channel_unit_economics"
    assert out["fallback_reason"] == "no credentials"


def test_deterministic_mode_never_calls_claude(db, monkeypatch):
    monkeypatch.setattr(settings, "COPILOT_MODE", "deterministic")
    monkeypatch.setattr(settings, "ANTHROPIC_API_KEY", "sk-test")

    def should_not_run(db, query):
        raise AssertionError("Claude called in deterministic mode")
    monkeypatch.setattr(llm_agent, "answer_with_claude", should_not_run)
    assert ProductCopilotService.process_query(db, "portfolio PAR30?")["engine"] == "deterministic"
