"""`questions.generate` with the OpenAI client faked: what the model says, and how it can fail."""

import json
from types import SimpleNamespace

import httpx2
import pytest
from openai import APIError

from app.ai import questions
from app.config import get_settings

GOOD = {
    "title": "Фотосинтез",
    "questions": [
        {"text": "Эмне?", "answers": ["a", "b", "c", "d"], "correct": 2},
        {"text": "Кайда?", "answers": ["x", "y"], "correct": 1},
        {"text": "", "answers": ["x", "y"], "correct": 1},  # no text: dropped
        {"text": "Качан?", "answers": ["x", "y"], "correct": 3},  # no such answer: dropped
    ],
}


@pytest.fixture
def model(monkeypatch):
    """Replaces the OpenAI client. Set `reply` to the text the model returns, or an exception."""
    state = SimpleNamespace(reply=json.dumps(GOOD), calls=[])

    class Responses:
        async def create(self, **kwargs):
            state.calls.append(kwargs)
            if isinstance(state.reply, Exception):
                raise state.reply
            return SimpleNamespace(output_text=state.reply)

    class Client:
        def __init__(self, **kwargs):
            self.responses = Responses()

    monkeypatch.setattr(questions, "AsyncOpenAI", Client)
    monkeypatch.setattr(get_settings(), "openai_api_key", "test-key")
    return state


async def test_valid_questions_come_back_padded_to_four_answers(model):
    title, items = await questions.generate("material", 5, "ky")
    assert title == "Фотосинтез"
    assert items == [
        {"text": "Эмне?", "answers": ["a", "b", "c", "d"], "correct": 2},
        {"text": "Кайда?", "answers": ["x", "y", "", ""], "correct": 1},
    ]
    call = model.calls[0]
    assert call["input"] == "material"
    assert "exactly 5 questions" in call["instructions"] and "Kyrgyz" in call["instructions"]
    assert call["text"]["format"]["strict"] is True


async def test_never_more_than_asked(model):
    _, items = await questions.generate("material", 1, "ru")
    assert len(items) == 1
    assert "Russian" in model.calls[0]["instructions"]


async def test_no_api_key_means_not_configured(monkeypatch):
    monkeypatch.setattr(get_settings(), "openai_api_key", "")
    with pytest.raises(questions.AiNotConfigured):
        await questions.generate("material", 5, "ky")


@pytest.mark.parametrize(
    "reply",
    [
        "not json",
        json.dumps({"title": "t", "questions": []}),  # nothing usable
        json.dumps({"title": "t", "questions": [{"text": "q", "answers": ["only one"], "correct": 1}]}),
        APIError("boom", httpx2.Request("POST", "https://api.openai.com"), body=None),
    ],
)
async def test_a_bad_reply_or_an_api_error_fails(model, reply):
    model.reply = reply
    with pytest.raises(questions.AiFailed):
        await questions.generate("material", 5, "ky")


async def test_the_route_turns_failures_into_codes(as_user, model):
    c, _ = await as_user("teach", role="teacher")
    form = {"count": "5", "language": "ky", "text": "Фотосинтез " * 20}
    model.reply = "not json"
    r = await c.post("/ai/questions", data=form)
    assert (r.status_code, r.json()["code"]) == (502, "AI_FAILED")
