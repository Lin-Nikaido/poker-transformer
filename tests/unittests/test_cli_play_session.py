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

from poker.cli.play import ConsoleActionSource
from poker.cli.play import _board
from poker.cli.play import _play
from poker.cli.play import _read_buy_in
from poker.cli.play import _show_result
from poker.cli.play import play
from poker.core.players.human_player import HumanPlayer
from poker.core.types.actions import Action
from poker.core.types.actions import ActionHistoryEntry
from poker.core.types.actions import ActionKind
from poker.core.types.cards import Card
from poker.core.types.cards import CardRank
from poker.core.types.cards import Suit
from poker.core.types.exceptions import QuitGameError
from poker.core.types.primitives import Seat
from poker.core.types.primitives import Street
from tests.mockups.game import MockGameEngine
from tests.mockups.game import make_game
from tests.mockups.models import make_request
from tests.mockups.play import FoldInput


def test_board_formats_each_street() -> None:
    cards = tuple(
        Card(rank=rank, suit=Suit.SPADES)
        for rank in (
            CardRank.ACE,
            CardRank.KING,
            CardRank.QUEEN,
            CardRank.JACK,
            CardRank.TEN,
        )
    )
    assert _board(cards=()) == "[]"
    assert _board(cards=cards) == "[As, Ks, Qs] [Js] [Ts]"


def test_play_command_runs_session() -> None:
    with patch(
        "poker.cli.play.asyncio.run",
        side_effect=lambda coroutine: coroutine.close(),
    ) as run:
        play()
    run.assert_called_once()


@pytest.mark.asyncio
async def test_show_result_renders_shown_hand_muck_and_payout(
    capsys: pytest.CaptureFixture[str],
) -> None:
    game = make_game(engine=MockGameEngine())
    result = await game.run_hand()
    human = game.get_player(seat=Seat.UTG)
    first = result.table_state.players[0]
    first.showed = True
    first.shown_hand = make_request(
        legal_kinds=(ActionKind.CHECK,)
    ).observation.private_hand
    first.payout = Decimal("5")
    result.table_state.players[1].showed = False
    await _show_result(result=result, human=human)
    output = capsys.readouterr().out
    assert "* UTG(Hiro): [As, Ks] Win pot (5)" in output
    assert "MP: [muck]" in output
    assert "=== Hand history ===" in output
    assert "=== Hand End ===" in output


@pytest.mark.asyncio
@pytest.mark.parametrize("street", (Street.FLOP, Street.TURN, Street.RIVER))
async def test_action_prompt_displays_current_empty_street(
    capsys: pytest.CaptureFixture[str],
    street: Street,
) -> None:
    request = make_request(legal_kinds=(ActionKind.CHECK,))
    state = request.observation.public_state
    state.street = street
    state.action_history.preflop.append(
        ActionHistoryEntry(
            actor=Seat.BB, action=Action(kind=ActionKind.CALL, amount=1)
        )
    )
    with patch("builtins.input", return_value="x"):
        await ConsoleActionSource().read_action(request=request)
    output = capsys.readouterr().out
    assert "BB: c 1\n--- flop ---" in output
    assert f"--- {street.value} ---\nUTG(Hiro): ?" in output
    if street is Street.FLOP:
        assert "--- turn ---" not in output


@pytest.mark.asyncio
async def test_action_prompt_shows_resolved_bet_sizes(
    capsys: pytest.CaptureFixture[str],
) -> None:
    request = make_request(
        legal_kinds=(ActionKind.FOLD, ActionKind.CALL, ActionKind.RAISE)
    )
    with patch("builtins.input", return_value="f"):
        await ConsoleActionSource().read_action(request=request)
    output = capsys.readouterr().out
    assert "c(1)" in output
    assert "x0.2: 2bb" in output
    assert "x0.5: 2.25bb," in output
    assert "x0.8: 3.00bb" in output


@pytest.mark.asyncio
async def test_action_prompt_shows_additional_chips_for_all_in(
    capsys: pytest.CaptureFixture[str],
) -> None:
    request = make_request(legal_kinds=(ActionKind.FOLD, ActionKind.RAISE))
    actor = request.observation.public_state.players[0]
    actor.street_bet = Decimal("0.5")
    actor.stack = Decimal("3.5")
    request.legal_actions.maximum_bet_or_raise_to = Decimal("4")
    with patch("builtins.input", return_value="r 0.5"):
        action = await ConsoleActionSource().read_action(request=request)
    output = capsys.readouterr().out
    assert "x0.5: 3.5bb as All-in" in output
    assert action.bet_size is not None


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
    first_start = output.index("=== Hand Start ===")
    history = output.index("=== Hand history ===", first_start)
    first_end = output.index("=== Hand End ===", history)
    second_start = output.index("=== Hand Start ===", first_end)
    assert first_start < history < first_end < second_start
    assert "--- preflop ---" in output
    assert "UTG(Hiro)" in output
    assert "BB(Hiro)" in output


@pytest.mark.asyncio
async def test_buy_in_rejects_invalid_amounts_and_accepts_positive() -> None:
    with patch("builtins.input", side_effect=("-1", "nan", "s 100")):
        assert await _read_buy_in() == Decimal("100")


@pytest.mark.asyncio
async def test_sit_out_is_selected_at_buy_in_prompt() -> None:
    with patch("builtins.input", return_value="o"):
        assert await _read_buy_in() == "o"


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
        patch("builtins.input", return_value="s 100"),
    ):
        with pytest.raises(QuitGameError):
            await _play()
    game.buy_in.assert_called_once_with(
        player_id=player_id, amount=Decimal("100")
    )


@pytest.mark.asyncio
@pytest.mark.parametrize("remaining", (1, 5))
async def test_busted_player_can_sit_out(remaining: int) -> None:
    player_id = uuid4()
    player = SimpleNamespace(player_id=player_id, seat=Seat.BTN, final_stack=0)
    game = MagicMock(player_count=remaining)
    with (
        patch("poker.cli.play.GameRunner", return_value=game),
        patch("poker.cli.play._show_result", new_callable=AsyncMock),
        patch(
            "poker.cli.play.play_usecase",
            new_callable=AsyncMock,
            side_effect=(SimpleNamespace(players=(player,)), QuitGameError()),
        ) as run_hand,
        patch("builtins.input", return_value="o"),
    ):
        if remaining == 1:
            await _play()
        else:
            with pytest.raises(QuitGameError):
                await _play()
    game.sit_out.assert_called_once_with(player_id=player_id)
    assert run_hand.await_count == (1 if remaining == 1 else 2)


@pytest.mark.asyncio
async def test_model_opponents_use_injected_model() -> None:
    from poker.core.models.poker_transformer import PokerTransformer
    from poker.core.players.model_player import ModelPlayer

    model = PokerTransformer()
    game = MagicMock()
    with (
        patch("poker.cli.play.GameRunner", return_value=game),
        patch(
            "poker.cli.play.play_usecase",
            new_callable=AsyncMock,
            side_effect=QuitGameError(),
        ),
    ):
        with pytest.raises(QuitGameError):
            await _play(model=model)
    opponents = [
        call.kwargs["player"] for call in game.seat_player.call_args_list[1:]
    ]
    assert len(opponents) == 5
    assert all(
        isinstance(player, ModelPlayer) and player.model is model
        for player in opponents
    )
    assert len({id(player.generator) for player in opponents}) == 5


@pytest.mark.asyncio
async def test_model_session_ends_after_sit_out(
    capsys: pytest.CaptureFixture[str],
) -> None:
    from poker.core.models.poker_transformer import PokerTransformer

    player = SimpleNamespace(player_id=uuid4(), seat=Seat.BTN, final_stack=0)
    game = MagicMock(player_count=5)
    with (
        patch("poker.cli.play.GameRunner", return_value=game),
        patch("poker.cli.play._show_result", new_callable=AsyncMock),
        patch(
            "poker.cli.play.play_usecase",
            new_callable=AsyncMock,
            return_value=SimpleNamespace(players=(player,)),
        ) as run_hand,
        patch("builtins.input", return_value="o"),
    ):
        await _play(model=PokerTransformer())
    assert run_hand.await_count == 1
    assert "six players" in capsys.readouterr().out
