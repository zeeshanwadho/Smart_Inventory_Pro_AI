# language: Python, file: tests/test_ai_assistant.py, target: Smart Inventory Pro — AI assistant tests
"""Tests for the OpenAI integration: key handling, failures, tool loop, grounding.

The OpenAI network is never touched — the assistant accepts an injected client,
and SDK exception classes are constructed locally.
"""
import json
from types import SimpleNamespace

import openai
import pytest

from src import ai_assistant, database
from src.auth import login_user, register_user
from src.inventory import add_product

try:  # openai >= 3 ships httpx2; older versions ship httpx
    import httpx2 as httpx
except ImportError:  # pragma: no cover
    import httpx


@pytest.fixture(autouse=True)
def isolated_db(monkeypatch, tmp_path):
    monkeypatch.setattr(database, "DB_PATH", tmp_path / "assistant.db")
    database.init_db()
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("OPENAI_MODEL", raising=False)
    yield


def make_user(name):
    ok, msg = register_user(name, "Password123")
    assert ok, msg
    return login_user(name, "Password123")


# --------------------------------------------------------------------------- #
# Fake OpenAI client
# --------------------------------------------------------------------------- #

def tool_call(name, arguments):
    return SimpleNamespace(
        id="call_1",
        function=SimpleNamespace(name=name, arguments=json.dumps(arguments)),
    )


def assistant_message(content=None, tool_calls=None):
    return SimpleNamespace(content=content, tool_calls=tool_calls)


def response(message):
    return SimpleNamespace(choices=[SimpleNamespace(message=message)])


class FakeCompletions:
    def __init__(self, script):
        self.script = list(script)
        self.calls = []

    def create(self, **kwargs):
        # Snapshot messages: ask() keeps appending to the same list after return.
        self.calls.append({**kwargs, "messages": list(kwargs["messages"])})
        if not self.script:
            raise AssertionError("Fake client ran out of scripted responses")
        item = self.script.pop(0)
        if isinstance(item, Exception):
            raise item
        return item


def fake_client(script):
    return SimpleNamespace(chat=SimpleNamespace(completions=FakeCompletions(script)))


def request():
    return httpx.Request("GET", "http://localhost")


# --------------------------------------------------------------------------- #
# API key handling
# --------------------------------------------------------------------------- #

def test_missing_api_key_raises_friendly_error():
    u = make_user("alice")
    with pytest.raises(ai_assistant.MissingAPIKeyError) as exc:
        ai_assistant.ask(u["id"], "How many products do I have?")
    message = str(exc.value)
    assert "OPENAI_API_KEY" in message
    assert ".env" in message


def test_has_api_key_reports_state(monkeypatch):
    assert ai_assistant.has_api_key() is False
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test")
    assert ai_assistant.has_api_key() is True
    assert ai_assistant.get_model() == "gpt-4o-mini"
    monkeypatch.setenv("OPENAI_MODEL", "gpt-4o")
    assert ai_assistant.get_model() == "gpt-4o"


# --------------------------------------------------------------------------- #
# Failure translation
# --------------------------------------------------------------------------- #

def test_connection_failure_is_friendly():
    u = make_user("alice")
    exc = openai.APIConnectionError(request=request())
    client = fake_client([exc])
    with pytest.raises(ai_assistant.ConnectionFailedError) as caught:
        ai_assistant.ask(u["id"], "How many products?", client=client)
    assert "internet" in str(caught.value).lower()


def test_rate_limit_is_friendly():
    u = make_user("alice")
    exc = openai.RateLimitError(
        "rate limited", response=httpx.Response(429, request=request()), body=None)
    client = fake_client([exc])
    with pytest.raises(ai_assistant.RateLimitedError) as caught:
        ai_assistant.ask(u["id"], "How many products?", client=client)
    assert "rate limit" in str(caught.value).lower()


def test_bad_api_key_is_friendly():
    u = make_user("alice")
    exc = openai.AuthenticationError(
        "bad key", response=httpx.Response(401, request=request()), body=None)
    client = fake_client([exc])
    with pytest.raises(ai_assistant.AuthFailedError) as caught:
        ai_assistant.ask(u["id"], "How many products?", client=client)
    assert "OPENAI_API_KEY" in str(caught.value)


def test_unexpected_error_is_caught_and_friendly():
    u = make_user("alice")
    client = fake_client([RuntimeError("boom")])
    with pytest.raises(ai_assistant.AssistantError) as caught:
        ai_assistant.ask(u["id"], "How many products?", client=client)
    assert "unexpected error" in str(caught.value).lower()


def test_empty_choices_is_reported():
    u = make_user("alice")
    client = fake_client([SimpleNamespace(choices=[])])
    with pytest.raises(ai_assistant.AssistantError) as caught:
        ai_assistant.ask(u["id"], "How many products?", client=client)
    assert "empty response" in str(caught.value).lower()


# --------------------------------------------------------------------------- #
# Input validation
# --------------------------------------------------------------------------- #

def test_empty_question_rejected():
    u = make_user("alice")
    with pytest.raises(ai_assistant.AssistantError):
        ai_assistant.ask(u["id"], "   ", client=fake_client([]))


def test_overlong_question_rejected():
    u = make_user("alice")
    with pytest.raises(ai_assistant.AssistantError) as caught:
        ai_assistant.ask(u["id"], "x" * 5000, client=fake_client([]))
    assert "too long" in str(caught.value).lower()


# --------------------------------------------------------------------------- #
# Grounding and the tool loop
# --------------------------------------------------------------------------- #

def test_system_prompt_contains_verified_snapshot():
    u = make_user("alice")
    add_product(u["id"], "AnchorProduct", "AN-1", "Gear", 250, 4, 5)   # low stock -> restock list
    prompt = ai_assistant.build_system_prompt(u["id"])
    assert '"total_products": 1' in prompt
    assert '"units_in_stock": 4' in prompt
    assert "AnchorProduct" in prompt          # snapshot carries real rows


def test_snapshot_is_scoped_to_current_user():
    a = make_user("alice")
    b = make_user("bob")
    add_product(a["id"], "AliceOnly", "AO-1", "Gear", 10, 1, 50)   # low stock -> appears in restock list
    add_product(b["id"], "BobOnly", "BO-1", "Gear", 10, 1, 50)
    prompt = ai_assistant.build_system_prompt(a["id"])
    assert "AliceOnly" in prompt
    assert "BobOnly" not in prompt


def test_tool_loop_feeds_real_data_to_the_model():
    u = make_user("alice")
    add_product(u["id"], "RealProduct", "RP-1", "Gear", 100, 4, 5)
    client = fake_client([
        response(assistant_message(content=None, tool_calls=[tool_call("stock_summary", {})])),
        response(assistant_message(content="You have 1 product with 4 units.")),
    ])
    reply = ai_assistant.ask(u["id"], "How many products are available?", client=client)
    assert reply == "You have 1 product with 4 units."
    assert len(client.chat.completions.calls) == 2

    # Second call must include the tool result with the real database figure.
    tool_messages = [m for m in client.chat.completions.calls[1]["messages"]
                     if m.get("role") == "tool"]
    assert len(tool_messages) == 1
    payload = json.loads(tool_messages[0]["content"])
    assert payload["total_products"] == 1
    assert payload["units_in_stock"] == 4


def test_unknown_tool_call_returns_error_to_model_not_crash():
    u = make_user("alice")
    client = fake_client([
        response(assistant_message(content=None, tool_calls=[tool_call("drop_everything", {})])),
        response(assistant_message(content="I could not find that data.")),
    ])
    reply = ai_assistant.ask(u["id"], "do something", client=client)
    assert reply == "I could not find that data."
    tool_messages = [m for m in client.chat.completions.calls[1]["messages"]
                     if m.get("role") == "tool"]
    assert "Unknown tool" in tool_messages[0]["content"]


def test_history_is_trimmed_and_cleaned():
    u = make_user("alice")
    history = []
    for i in range(20):
        history.append({"role": "user", "content": f"q{i}"})
        history.append({"role": "assistant", "content": f"a{i}"})
    history.append({"role": "tool", "content": "should be dropped"})
    client = fake_client([response(assistant_message(content="ok"))])
    ai_assistant.ask(u["id"], "final question", history=history, client=client)
    sent = client.chat.completions.calls[0]["messages"]
    assert sent[0]["role"] == "system"
    assert sent[-1] == {"role": "user", "content": "final question"}
    contents = [m["content"] for m in sent]
    assert "should be dropped" not in contents
    # 1 system + capped history + current question
    assert len(sent) <= 1 + ai_assistant.MAX_HISTORY_MESSAGES + 1
    # Oldest turns fell off the front.
    assert "q0" not in contents


def test_tool_round_trip_stops_at_cap():
    """An endless tool-call stream ends with a friendly message, not a hang."""
    u = make_user("alice")
    script = [response(assistant_message(content=None,
                                         tool_calls=[tool_call("stock_summary", {})]))
              for _ in range(ai_assistant.MAX_TOOL_ROUNDS + 2)]
    client = fake_client(script)
    with pytest.raises(ai_assistant.AssistantError) as caught:
        ai_assistant.ask(u["id"], "keep looking", client=client)
    assert "too many data lookups" in str(caught.value)
    assert len(client.chat.completions.calls) == ai_assistant.MAX_TOOL_ROUNDS
