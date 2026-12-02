# Copyright (c) 2026 YourIndependence. All rights reserved.
#
# This software is the confidential and proprietary information of
# YourIndependence. Unauthorized copying, distribution,
# modification, or use outside the organization is strictly prohibited.
#
# For internal use only.
# developer team.
import asyncio
import json
import sys

import pytest


@pytest.mark.asyncio
@pytest.mark.parametrize("preflop", ("c", "r 0.5"))
async def test_scripted_cli_hand_reaches_river_and_protects_private_cards(
    preflop: str,
) -> None:
    command = [sys.executable, "-m", "tests.mockups.cli_scenario"]
    if preflop.startswith("r"):
        command.append("raise")
    process = await asyncio.create_subprocess_exec(
        *command,
        stdin=asyncio.subprocess.PIPE,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    stdout, stderr = await asyncio.wait_for(
        process.communicate(f"{preflop}\nx\nx\nx\n".encode()), timeout=60
    )
    assert process.returncode == 0, stderr.decode()
    output = stdout.decode().replace("\r\n", "\n")
    turn_output = output.split("=== Hand result ===")[0]
    assert "--- preflop ---" in turn_output
    assert "--- flop ---" in turn_output
    assert "--- turn ---" in turn_output
    assert "--- river ---\nSB: x\nBB: x\nUTG(Hiro): ?" in turn_output
    assert "=== Hand history ===" in output
    assert "=== Hand End ===" in output
    marker = next(
        line
        for line in stderr.decode().splitlines()
        if line.startswith("PRIVATE_HANDS=")
    )
    metadata = json.loads(marker.removeprefix("PRIVATE_HANDS="))
    result_output = output.split("=== Hand result ===", maxsplit=1)[1]
    for seat, cards in metadata["hands"].items():
        hand = "[" + ", ".join(cards) + "]"
        assert hand not in turn_output
        assert (hand in result_output) == metadata["shown"][seat]
    if preflop.startswith("r"):
        assert "UTG(Hiro): r 2.25" in output


@pytest.mark.asyncio
async def test_scripted_cli_session_rotates_seats_and_carries_stacks() -> None:
    process = await asyncio.create_subprocess_exec(
        sys.executable,
        "-m",
        "tests.mockups.cli_scenario",
        "two",
        stdin=asyncio.subprocess.PIPE,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    stdout, stderr = await asyncio.wait_for(
        process.communicate(b"c\nx\nx\nx\nx\nx\nx\nx\n"), timeout=60
    )
    assert process.returncode == 0, stderr.decode()
    output = stdout.decode()
    assert output.count("=== Hand result ===") == 2
    assert "UTG(Hiro)" in output
    assert "BB(Hiro)" in output
    marker = next(
        line
        for line in stderr.decode().splitlines()
        if line.startswith("PRIVATE_HANDS=")
    )
    first, second = json.loads(marker.removeprefix("PRIVATE_HANDS="))[
        "results"
    ]
    final_stacks = {
        player["playerId"]: player["finalStack"] for player in first["players"]
    }
    initial_stacks = {
        player["playerId"]: player["startingStack"]
        for player in second["players"]
    }
    assert initial_stacks == final_stacks
    assert first["handId"] != second["handId"]


@pytest.mark.asyncio
async def test_play_command_completes_hand() -> None:
    process = await asyncio.create_subprocess_exec(
        sys.executable,
        "-m",
        "poker.cli",
        "play",
        stdin=asyncio.subprocess.PIPE,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    stdout, stderr = await asyncio.wait_for(
        process.communicate(b"f\nq\n"), timeout=60
    )
    output = stdout.decode()
    assert process.returncode == 0, stderr.decode()
    assert "Your cards:" in output
    assert "Hand result" in output
    assert "UTG" in output
    assert "Players:" in output
    assert "Hiro" in output
    assert "Hand history" in output
    assert "SB: 0.5" in output
    assert "BB: 1" in output


@pytest.mark.asyncio
async def test_play_command_against_untrained_model() -> None:
    process = await asyncio.create_subprocess_exec(
        sys.executable,
        "-m",
        "poker.cli",
        "play",
        "--model",
        stdin=asyncio.subprocess.PIPE,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    stdout, stderr = await asyncio.wait_for(
        process.communicate(b"f\nq\n"), timeout=60
    )
    assert process.returncode == 0, stderr.decode()
    output = stdout.decode()
    assert "untrained model" in output
    assert "Your cards:" in output
    assert "Hand result" in output
