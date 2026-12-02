# Copyright (c) 2026 YourIndependence. All rights reserved.

from pathlib import Path

import torch
from typer.testing import CliRunner

from poker.cli.__main__ import app
from poker.core.types.actions import ActionKind
from poker.core.types.decisions import PlayerDecision
from tests.mockups.models import make_request


def test_training_resume_and_inference(tmp_path: Path) -> None:
    runner = CliRunner()
    checkpoint = tmp_path / "model.pt"
    request_file = tmp_path / "request.json"
    request = make_request(legal_kinds=(ActionKind.FOLD, ActionKind.CALL))
    request_file.write_text(request.model_dump_json(), encoding="utf-8")
    first = runner.invoke(
        app,
        [
            "learn",
            "--checkpoint",
            str(checkpoint),
            "--seed",
            "7",
            "--rollout-size",
            "2",
            "--batch-size",
            "1",
            "--epoch",
            "1",
        ],
    )
    assert first.exit_code == 0, first.output
    saved = torch.load(checkpoint, weights_only=True)
    assert saved["ppo_config"]["batch_size"] == 1
    assert saved["ppo_config"]["update_epochs"] == 1
    duplicate = runner.invoke(app, ["learn", "--checkpoint", str(checkpoint)])
    assert duplicate.exit_code != 0
    resumed = runner.invoke(
        app, ["learn", "--checkpoint", str(checkpoint), "--resume"]
    )
    assert resumed.exit_code == 0, resumed.output
    result = runner.invoke(
        app,
        [
            "infer",
            "--checkpoint",
            str(checkpoint),
            "--request",
            str(request_file),
            "--seed",
            "4",
        ],
    )
    assert result.exit_code == 0, result.output
    decision = PlayerDecision.model_validate_json(result.stdout)
    assert decision.action.kind in request.legal_actions.action_kinds
    assert decision.policy_trace.policy_version == "2"
    evaluation = runner.invoke(
        app, ["evaluate", "--checkpoint", str(checkpoint)]
    )
    assert evaluation.exit_code == 0
    assert "not match evaluation" in evaluation.output
