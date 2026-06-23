"""CLI оператора: проверка аргументов; CRUD в БД повторяет протестированный путь регистрации."""

from __future__ import annotations

import argparse

import pytest

from backend import cli


def test_create_rejects_non_identifier_username() -> None:
    args = argparse.Namespace(username="1bad", email="a@example.com", password="password123")
    assert cli._create(args) == 2


def test_create_rejects_short_password() -> None:
    args = argparse.Namespace(username="ok", email="a@example.com", password="short")
    assert cli._create(args) == 2


def test_run_forward_skips_without_system_token(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """The always-on cron is a clean no-op (exit 0, no DB/broker) when no system token is set."""
    monkeypatch.delenv("TINVEST_TOKEN", raising=False)
    assert cli._run_forward(argparse.Namespace()) == 0
    assert "TINVEST_TOKEN not set" in capsys.readouterr().out


def test_parser_requires_a_subcommand() -> None:
    with pytest.raises(SystemExit):
        cli.build_parser().parse_args([])


def test_parser_accepts_known_commands() -> None:
    for argv in (["create-user", "u", "u@e.com"], ["disable-user", "u"], ["delete-user", "u"]):
        assert cli.build_parser().parse_args(argv).command == argv[0]
