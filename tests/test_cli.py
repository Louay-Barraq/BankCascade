"""Smoke tests for the CLI skeleton."""

from typer.testing import CliRunner

from cascade.cli import app

COMMANDS = [
    "prepare-data",
    "train-s1",
    "calibrate",
    "llm-probe",
    "run-static",
    "run-rounds",
    "plots",
    "predict",
]


def test_all_commands_registered() -> None:
    result = CliRunner().invoke(app, ["--help"])
    assert result.exit_code == 0
    for cmd in COMMANDS:
        assert cmd in result.output
