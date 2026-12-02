# Copyright (c) 2026 YourIndependence. All rights reserved.

from typer.testing import CliRunner

from poker.cli.__main__ import app


def test_step12_commands_are_available() -> None:
    runner = CliRunner()
    for command in ("learn", "infer", "evaluate"):
        result = runner.invoke(app, [command, "--help"])
        assert result.exit_code == 0
