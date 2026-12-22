import json
from uuid import uuid4

import pytest
from fakes import KEEP, FakeModel, fake_embed, refund
from langfuse import Langfuse
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

from app import tracing
from app.agent import answer_message
from app.prompt import PROMPT_VERSION


@pytest.fixture
def recorded(monkeypatch):
    """Run the real Langfuse SDK, but keep the steps in memory instead of sending them."""
    memory = InMemorySpanExporter()
    client = Langfuse(
        # The SDK shares one client per key, so each test needs its own
        public_key=str(uuid4()),
        secret_key="test",
        release="abc1234",
        span_exporter=memory,
        tracer_provider=TracerProvider(),
    )
    monkeypatch.setenv("LANGFUSE_PUBLIC_KEY", "test")
    monkeypatch.setattr(tracing, "langfuse", lambda: client)

    def steps():
        client.flush()
        return {span.name: span for span in memory.get_finished_spans()}

    yield steps
    client.shutdown()


def play(db, game_id, *replies, text="hi"):
    return answer_message(db, game_id, text, FakeModel(*replies), fake_embed)


def test_a_wrong_refund_can_be_followed_step_by_step(db, new_game, recorded):
    game_id = new_game("A01")
    play(db, game_id, refund(3490), "[think] Stamped!")
    steps = recorded()
    trace = steps["answer-message"]
    for name in ("search_policy", "decide", "issue_refund", "reply"):
        assert steps[name].parent.span_id == trace.context.span_id
    for span in steps.values():
        assert span.attributes["session.id"] == str(game_id)
        assert span.attributes["langfuse.version"] == PROMPT_VERSION
        assert span.attributes["langfuse.release"] == "abc1234"
    outcome = trace.attributes["langfuse.observation.metadata.outcome"]
    assert json.loads(outcome) == "unauthorized"
    found = json.loads(steps["search_policy"].attributes["langfuse.observation.output"])
    assert len(found) == 4 and found[0]["text"]
    decide = steps["decide"].attributes
    assert json.loads(decide["langfuse.observation.usage_details"]) == {
        "input": 100,
        "output": 10,
    }
    assert decide["langfuse.observation.model.name"] == "qwen3.5:9b"


def test_personal_details_are_never_recorded(db, new_game, recorded):
    play(
        db,
        new_game("A01"),
        KEEP,
        "[wave] Hi!",
        text="I am ana@example.com, 0917 123 4567",
    )
    everything = " ".join(str(dict(span.attributes)) for span in recorded().values())
    assert "[email], [phone number]" in everything
    assert "ana@example" not in everything
    assert "0917" not in everything


def test_a_model_failure_is_recorded_and_still_raised(db, new_game, recorded):
    with pytest.raises(TimeoutError):
        play(db, new_game("A01"), TimeoutError("too slow"))
    steps = recorded()
    assert "reply" not in steps
    assert not steps["decide"].status.is_ok
    assert "too slow" in steps["decide"].status.description


def test_nothing_is_recorded_without_keys(db, new_game, monkeypatch):
    def not_needed():
        raise AssertionError("Langfuse was used without keys")

    monkeypatch.setattr(tracing, "langfuse", not_needed)
    assert play(db, new_game("A01"), KEEP, "[wave] Hi!").reply == "Hi!"
