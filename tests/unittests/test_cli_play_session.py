# Copyright (c) 2026 YourIndependence. All rights reserved.
#
# This software is the confidential and proprietary information of
# YourIndependence. Unauthorized copying, distribution,
# modification, or use outside the organization is strictly prohibited.
#
# For internal use only.
# developer team.
from unittest.mock import patch

import pytest

from poker.cli.play import _play
from poker.core.players.human_player import HumanPlayer
from tests.mockups.play import FoldInput


@pytest.mark.asyncio
async def test_play_rotates_human_seat_across_hands(
    capsys: pytest.CaptureFixture[str],
) -> None:
    inputs = iter(("f", "", "q"))
    with (
        patch(
            "poker.cli.play.RandomPlayer",
            side_effect=lambda: HumanPlayer(action_source=FoldInput()),
        ),
        patch("builtins.input", side_effect=lambda prompt: next(inputs)),
    ):
        await _play()

    output = capsys.readouterr().out
    assert output.count("=== Hand result ===") == 2
    assert "UTG(Hiro)" in output
    assert "BB(Hiro)" in output
