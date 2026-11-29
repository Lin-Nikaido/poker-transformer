# Copyright (c) 2026 YourIndependence. All rights reserved.
"""Physical seating and blind rotation through the real game engine."""

from decimal import Decimal

import pytest

from poker.core.game_runner.game_runner import GameRunner
from poker.core.types.actions import Action
from poker.core.types.actions import ActionKind
from poker.core.types.primitives import Seat
from poker.infrastructure.game_engine.pokerkit_engine import PokerKitGameEngine
from tests.mockups.game import MockPlayer
from tests.mockups.game import ScriptedPlayer
from tests.mockups.ids import mock_uuid


@pytest.mark.asyncio
@pytest.mark.parametrize("leaving", range(6))
async def test_sit_out_keeps_one_big_and_dead_positions(leaving: int) -> None:
    game = GameRunner(engine=PokerKitGameEngine())
    for index in range(6):
        game.seat_player(
            player=ScriptedPlayer(player_id=mock_uuid(index)), table_seat=index
        )

    first = await game.run_hand()
    game.sit_out(player_id=mock_uuid(leaving))
    second = await game.run_hand()

    by_seat = {player.seat: player.player_id for player in second.players}
    assert len(second.players) == 5
    assert by_seat[Seat.BB] == mock_uuid(1 if leaving == 0 else 0)
    if leaving == 5:
        assert Seat.SB not in by_seat
        assert all(
            blind.amount != Decimal("0.5")
            for blind in second.table_state.blinds
        )
    else:
        assert by_seat[Seat.SB] == mock_uuid(5)
    if leaving == 4:
        assert Seat.BTN not in by_seat
    else:
        assert by_seat[Seat.BTN] == mock_uuid(4)
    first_stacks = {p.player_id: p.final_stack for p in first.players}
    assert all(
        p.starting_stack == first_stacks[p.player_id] for p in second.players
    )
    assert sum(p.net_profit for p in second.players) == 0


@pytest.mark.asyncio
async def test_heads_up_transition_alternates_big_blind_and_continues() -> (
    None
):
    game = GameRunner(engine=PokerKitGameEngine())
    for index in range(6):
        game.seat_player(
            player=ScriptedPlayer(player_id=mock_uuid(index)), table_seat=index
        )
    await game.run_hand()
    for index in (1, 2, 3, 4):
        game.sit_out(player_id=mock_uuid(index))

    first = await game.run_hand()
    second = await game.run_hand()
    for result, bb, sb in ((first, 0, 5), (second, 5, 0)):
        by_seat = {player.seat: player.player_id for player in result.players}
        assert by_seat == {Seat.SB: mock_uuid(sb), Seat.BB: mock_uuid(bb)}
        assert [
            (blind.seat, blind.amount) for blind in result.table_state.blinds
        ] == [(Seat.SB, Decimal("0.5")), (Seat.BB, Decimal("1"))]
        assert result.table_state.action_history.preflop[0].actor is Seat.SB
        assert sum(p.net_profit for p in result.players) == 0


@pytest.mark.asyncio
async def test_successive_sit_outs_continue_from_six_to_two_players() -> None:
    game = GameRunner(engine=PokerKitGameEngine())
    for index in range(6):
        game.seat_player(
            player=ScriptedPlayer(player_id=mock_uuid(index)), table_seat=index
        )
    result = await game.run_hand()
    for leaving in (4, 2, 5, 3):
        previous_bb = next(
            p.player_id for p in result.players if p.seat is Seat.BB
        )
        game.sit_out(player_id=mock_uuid(leaving))
        result = await game.run_hand()
        new_bb = next(p.player_id for p in result.players if p.seat is Seat.BB)
        assert new_bb != previous_bb
        assert len(result.players) == game.player_count
        assert sum(p.net_profit for p in result.players) == 0


@pytest.mark.asyncio
async def test_heads_up_big_blind_acts_first_after_flop() -> None:
    game = GameRunner(engine=PokerKitGameEngine())
    check = Action(kind=ActionKind.CHECK)
    sb = MockPlayer(
        actions=[Action(kind=ActionKind.CALL), check, check, check]
    )
    bb = MockPlayer(actions=[check, check, check, check])
    game.seat_player(player=sb, table_seat=4)
    game.seat_player(player=bb, table_seat=5)
    result = await game.run_hand()
    assert result.table_state.action_history.preflop[0].actor is Seat.SB
    for street in ("flop", "turn", "river"):
        assert [
            entry.actor
            for entry in getattr(result.table_state.action_history, street)
        ] == [Seat.BB, Seat.SB]
