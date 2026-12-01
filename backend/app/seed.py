"""Demo data for a development database: one user of every staff role, a group of students and a quiz.

Run: python -m app.cli seed (or `make seed`). Safe to run again: what already exists is kept.
Every account gets the same known password (AARY_SEED_PASSWORD, default below), so a person or an
agent can sign in at once. Refused when AARY_ENV is production.
"""

import os

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.models.group import Group
from app.models.quiz import Quiz
from app.repositories import users as user_repo
from app.schemas.quiz import Question, QuizIn
from app.services import quizzes as quiz_service
from app.services import users as user_service

DEFAULT_PASSWORD = "manas-2026-dev"  # passes the password policy for every seed account
GROUP_NAME = "Демо 10-А"
QUIZ_TITLE = "Демо викторина"

# (login, role, first name, last name)
USERS = [
    ("seed-super", "superadmin", "Демо", "Суперадмин"),
    ("seed-admin", "admin", "Демо", "Админ"),
    ("seed-teacher", "teacher", "Демо", "Мугалим"),
    ("seed-jury", "teacher", "Демо", "Калыстар"),
    ("seed-student1", "student", "Асель", "Демо"),
    ("seed-student2", "student", "Бакыт", "Демо"),
    ("seed-student3", "student", "Нурлан", "Демо"),
]

QUESTIONS = [
    {"text": "2 + 2 = ?", "answers": ["3", "4", "5", "22"], "correct": 2},
    {"text": "Кыргызстандын борбору?", "answers": ["Ош", "Нарын", "Бишкек", "Каракол"], "correct": 3},
    {"text": "Самая длинная река Кыргызстана?", "answers": ["Нарын", "Чу", "Талас", "Сох"], "correct": 1},
]


class SeedRefused(Exception):
    pass


def seed_password() -> str:
    return os.environ.get("AARY_SEED_PASSWORD") or DEFAULT_PASSWORD


async def _group(session: AsyncSession) -> Group:
    group = await session.scalar(select(Group).where(func.lower(Group.name) == GROUP_NAME.lower()))
    if group is None:
        group = Group(name=GROUP_NAME)
        session.add(group)
        await session.commit()
    return group


async def seed(session: AsyncSession) -> list[str]:
    """Creates what is missing. Returns the logins it created."""
    if get_settings().env == "production":
        raise SeedRefused("AARY_ENV is production: demo accounts are for development databases only")
    password = seed_password()
    group = await _group(session)
    created: list[str] = []
    for login, role, first_name, last_name in USERS:
        if await user_repo.get_by_login(session, login):
            continue
        await user_service.create_user(
            session,
            first_name,
            last_name,
            login,
            role,
            group_id=group.id if role == "student" else None,
            password=password,
        )
        created.append(login)

    teacher = await user_repo.get_by_login(session, "seed-teacher")
    assert teacher is not None
    exists = await session.scalar(
        select(Quiz.id).where(Quiz.owner_id == teacher.id, Quiz.title == QUIZ_TITLE)
    )
    if exists is None:
        questions = [Question(id=f"q{i}", seconds=20, **q) for i, q in enumerate(QUESTIONS, 1)]
        await quiz_service.create(session, teacher, QuizIn(title=QUIZ_TITLE, questions=questions))
    return created


def describe() -> str:
    lines = [f"  {login:<14} {role}" for login, role, *_ in USERS]
    return "\n".join(["Demo accounts (password: AARY_SEED_PASSWORD or the default in app/seed.py):", *lines])
