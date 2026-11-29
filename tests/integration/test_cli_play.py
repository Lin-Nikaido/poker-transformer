# Copyright (c) 2026 YourIndependence. All rights reserved.
#
# This software is the confidential and proprietary information of
# YourIndependence. Unauthorized copying, distribution,
# modification, or use outside the organization is strictly prohibited.
#
# For internal use only.
# developer team.
import asyncio
import sys

import pytest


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
