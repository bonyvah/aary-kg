from app.cli import create_admin
from app.db import SessionLocal
from app.repositories import users as repo


async def test_create_admin_cli(capsys):
    assert await create_admin("first", "First", "Admin") == 0
    assert "Password (shown once)" in capsys.readouterr().out
    async with SessionLocal() as s:
        u = await repo.get_by_login(s, "first")
        assert u and u.role == "admin"
    assert await create_admin("first", "Again", "Admin") == 1


async def test_create_superadmin_cli(capsys):
    from app.cli import create_superadmin

    assert await create_superadmin("boss", "Boss", "Super") == 0
    assert "Superadmin created" in capsys.readouterr().out
    async with SessionLocal() as s:
        u = await repo.get_by_login(s, "boss")
        assert u and u.role == "superadmin"


async def test_create_admin_reports_the_error_code_and_field(capsys):
    assert await create_admin("x", "First", "Admin") == 1  # login too short
    assert capsys.readouterr().out.startswith("error: ")


async def test_seed_cli_creates_then_finds_everything(capsys):
    from app.cli import run_seed

    assert await run_seed() == 0
    assert "seed-admin" in capsys.readouterr().out
    assert await run_seed() == 0
    assert "Created: nothing, everything was there" in capsys.readouterr().out


async def test_seed_cli_refuses_production(monkeypatch, capsys):
    from app.cli import run_seed
    from app.config import get_settings

    monkeypatch.setattr(get_settings(), "env", "production")
    assert await run_seed() == 1
    assert "error: AARY_ENV is production" in capsys.readouterr().out


def test_main_dispatches_and_exits_with_the_command_code(monkeypatch):
    import sys

    import pytest

    from app import cli

    calls = []

    async def fake_seed():
        calls.append("seed")
        return 0

    async def fake_admin(login, first_name, last_name):
        calls.append((login, first_name, last_name))
        return 1

    monkeypatch.setattr(cli, "run_seed", fake_seed)
    monkeypatch.setitem(cli.COMMANDS, "create-admin", fake_admin)
    monkeypatch.setattr(sys, "argv", ["app.cli", "seed"])
    with pytest.raises(SystemExit) as done:
        cli.main()
    assert done.value.code == 0
    argv = ["app.cli", "create-admin", "--login", "aida", "--first-name", "Aida", "--last-name", "Ali"]
    monkeypatch.setattr(sys, "argv", argv)
    with pytest.raises(SystemExit) as done:
        cli.main()
    assert done.value.code == 1
    assert calls == ["seed", ("aida", "Aida", "Ali")]
    monkeypatch.setattr(sys, "argv", ["app.cli", "create-admin", "--login", "aida"])
    with pytest.raises(SystemExit) as done:
        cli.main()
    assert done.value.code == 2  # argparse: required arguments missing
