import pytest
from sqlalchemy import select

from app.config import get_settings
from app.db import SessionLocal
from app.models.quiz import Quiz
from app.seed import USERS, SeedRefused, seed, seed_password
from tests.conftest import login_as


async def test_seed_creates_every_account_and_a_quiz_once(client):
    async with SessionLocal() as session:
        first = await seed(session)
        again = await seed(session)
        quizzes = (await session.scalars(select(Quiz))).all()
    assert first == [login for login, *_ in USERS]
    assert again == []
    assert len(quizzes) == 1 and len(quizzes[0].questions) == 3
    await login_as(client, "seed-teacher", seed_password())


async def test_seed_refuses_a_production_database(monkeypatch):
    monkeypatch.setattr(get_settings(), "env", "production")
    async with SessionLocal() as session:
        with pytest.raises(SeedRefused):
            await seed(session)
