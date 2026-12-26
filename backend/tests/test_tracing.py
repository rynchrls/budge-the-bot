import json
from uuid import uuid4

import httpx
import pytest
from fakes import KEEP, FakeModel, fake_embed, refund
from langfuse import Langfuse
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

from app import tracing
from app.agent import answer_message
from app.games import MAX_TRIES
from app.prompt import PROMPT_VERSIONS


@pytest.fixture
def recorded(monkeypatch):
    """Run the real Langfuse SDK, but keep the steps in memory instead of sending them."""
    memory = InMemorySpanExporter()
    provider = TracerProvider()

    class InMemoryLangfuse(Langfuse):
        def __init__(self, **settings):
            super().__init__(span_exporter=memory, tracer_provider=provider, **settings)

    # The SDK shares one client per key, so each test needs its own
    monkeypatch.setenv("LANGFUSE_PUBLIC_KEY", str(uuid4()))
    monkeypatch.setenv("LANGFUSE_SECRET_KEY", "test")
    monkeypatch.setattr(tracing, "Langfuse", InMemoryLangfuse)
    monkeypatch.setattr(tracing, "current_git_sha", lambda: "abc1234")
    client = tracing.langfuse.__wrapped__()
    monkeypatch.setattr(tracing, "langfuse", lambda: client)

    def steps():
        client.flush()
        return {span.name: span for span in memory.get_finished_spans()}

    steps.provider = provider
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
        assert span.attributes["langfuse.version"] == PROMPT_VERSIONS["trainee"]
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


def test_only_our_own_steps_are_sent(recorded):
    with tracing.step("generation", "decide"):
        # What the Anthropic package does during a call
        tracer = recorded.provider.get_tracer("com.anthropic.sdk.python")
        with tracer.start_as_current_span("anthropic.messages.create") as span:
            span.set_attribute("gen_ai.request.model", "claude-haiku-5-5")
    assert list(recorded()) == ["decide"]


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


def test_a_failed_try_and_its_repeat_share_a_trace(db, new_game, recorded):
    game_id = new_game("A01")
    with pytest.raises(TimeoutError), db.transaction():
        play(db, game_id, TimeoutError("too slow"))
    first = recorded()["answer-message"].context.trace_id
    play(db, game_id, KEEP, "[wave] Hi!")
    second = recorded()["answer-message"].context.trace_id
    play(db, game_id, KEEP, "[wave] Hi!")
    third = recorded()["answer-message"].context.trace_id
    assert first == second != third


class FakeTraces:
    """Stands in for the part of Langfuse that deletes traces."""

    def __init__(self, error=None):
        self.error = error
        self.deleted = []
        self.api = self.trace = self

    def delete_multiple(self, trace_ids, request_options):
        if self.error:
            raise self.error
        self.deleted += trace_ids


def use(monkeypatch, fake):
    monkeypatch.setenv("LANGFUSE_PUBLIC_KEY", "test")
    monkeypatch.setattr(tracing, "langfuse", lambda: fake)


def test_every_trace_of_a_game_is_deleted(db, new_game, recorded, monkeypatch):
    game_id = new_game("A01")
    for _ in range(MAX_TRIES):
        play(db, game_id, KEEP, "[wave] Hi!")
    last = format(recorded()["answer-message"].context.trace_id, "032x")
    fake = FakeTraces()
    use(monkeypatch, fake)
    assert tracing.delete_traces([game_id])
    assert len(set(fake.deleted)) == MAX_TRIES
    assert last in fake.deleted


def test_a_failed_deletion_does_not_stop_the_game(monkeypatch):
    use(monkeypatch, FakeTraces(httpx.ConnectTimeout("down")))
    assert not tracing.delete_traces([uuid4()])


def test_nothing_to_delete_asks_nothing(monkeypatch):
    use(monkeypatch, FakeTraces(httpx.ConnectTimeout("down")))
    assert tracing.delete_traces([])
    monkeypatch.delenv("LANGFUSE_PUBLIC_KEY")
    assert tracing.delete_traces([uuid4()])
