# Copyright (c) 2026 YourIndependence. All rights reserved.
#
# This software is the confidential and proprietary information of
# YourIndependence. Unauthorized copying, distribution,
# modification, or use outside the organization is strictly prohibited.
#
# For internal use only.
# developer team.
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import AsyncMock
from unittest.mock import MagicMock
from unittest.mock import patch
from uuid import uuid4

import pytest

from poker.cli.play import QuitGameError
from poker.cli.play import _play
from poker.cli.play import _read_buy_in
from poker.core.players.human_player import HumanPlayer
from poker.core.types.primitives import Seat
from tests.mockups.play import FoldInput


@pytest.mark.asyncio
async def test_play_rotates_human_seat_across_hands(
    capsys: pytest.CaptureFixture[str],
) -> None:
    inputs = iter(("f", "q"))
    with (
        patch(
            "poker.cli.play.RandomPlayer",
            side_effect=lambda: HumanPlayer(action_source=FoldInput()),
        ),
        patch("builtins.input", side_effect=lambda prompt: next(inputs)),
    ):
        with pytest.raises(QuitGameError):
            await _play()

    output = capsys.readouterr().out
    assert output.count("=== Hand result ===") >= 2
    assert "UTG(Hiro)" in output
    assert "BB(Hiro)" in output


@pytest.mark.asyncio
async def test_buy_in_rejects_invalid_amounts_and_accepts_positive() -> None:
    with patch("builtins.input", side_effect=("-1", "nan", "100")):
        assert await _read_buy_in() == Decimal("100")


@pytest.mark.asyncio
@pytest.mark.parametrize("answer", ("", "n"))
async def test_buy_in_defaults_to_quit(answer: str) -> None:
    with patch("builtins.input", return_value=answer):
        assert await _read_buy_in() is None


@pytest.mark.asyncio
async def test_busted_player_receives_entered_buy_in() -> None:
    player_id = uuid4()
    player = SimpleNamespace(player_id=player_id, seat=Seat.BTN, final_stack=0)
    result = SimpleNamespace(players=(player,))
    game = MagicMock()
    with (
        patch("poker.cli.play.GameRunner", return_value=game),
        patch("poker.cli.play._show_result", new_callable=AsyncMock),
        patch(
            "poker.cli.play.play_usecase",
            new_callable=AsyncMock,
            side_effect=(result, QuitGameError()),
        ),
        patch("builtins.input", return_value="100"),
    ):
        with pytest.raises(QuitGameError):
            await _play()
    game.buy_in.assert_called_once_with(
        player_id=player_id, amount=Decimal("100")
    )
