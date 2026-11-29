# Copyright (c) 2026 YourIndependence. All rights reserved.
#
# This software is the confidential and proprietary information of
# YourIndependence. Unauthorized copying, distribution,
# modification, or use outside the organization is strictly prohibited.
#
# For internal use only.
# developer team.
from decimal import Decimal
from uuid import uuid4

import pytest

from poker.core.players.human_player import HumanPlayer
from poker.core.types.actions import Action
from poker.core.types.actions import ActionKind
from poker.core.types.actions import BetSize
from poker.core.types.decisions import DecisionRequest
from poker.core.types.primitives import Seat
from poker.core.types.primitives import Street
from poker.infrastructure.game_engine.pokerkit_engine import PokerKitGameEngine
from tests.mockups.console import MockActionSource


async def _submit_player_action(
    *,
    engine: PokerKitGameEngine,
    action: Action,
) -> Action:
    player = HumanPlayer(action_source=MockActionSource(action=action))
    seat = engine.acting_seat
    assert seat is not None
    request = DecisionRequest(
        player_id=player.player_id,
        hand_id=uuid4(),
        revision=0,
        observation=engine.get_observation(seat=seat),
        legal_actions=engine.get_legal_actions(),
    )
    decision = await player.select_action(request=request)
    assert decision.action.bet_size is None
    return engine.submit_action(action=decision.action)


@pytest.mark.parametrize(
    ("bet_size", "expected_target"),
    (
        (BetSize.POT_20, Decimal("2")),
        (BetSize.POT_50, Decimal("2.25")),
        (BetSize.POT_80, Decimal("3")),
        (BetSize.POT_100, Decimal("3.5")),
        (BetSize.POT_150, Decimal("4.75")),
        (BetSize.POT_200, Decimal("6")),
    ),
)
@pytest.mark.asyncio
async def test_player_resolves_preflop_raise_before_engine_execution(
    bet_size: BetSize,
    expected_target: Decimal,
) -> None:
    engine = PokerKitGameEngine()
    engine.start_hand(starting_stacks=(Decimal("100"),) * 6)

    applied = await _submit_player_action(
        engine=engine, action=Action(kind=ActionKind.RAISE, bet_size=bet_size)
    )

    assert applied.amount == expected_target
    observation = engine.get_observation(seat=Seat.MP)
    assert observation.public_state.players[0].street_bet == expected_target
    assert (
        observation.public_state.players[0].stack
        == Decimal("100") - expected_target
    )


@pytest.mark.parametrize("target_amount", (Decimal("40"), Decimal("50")))
@pytest.mark.asyncio
async def test_player_converts_half_stack_reraise_to_all_in(
    target_amount: Decimal,
) -> None:
    engine = PokerKitGameEngine()
    engine.start_hand(starting_stacks=(Decimal("80"),) * 6)
    engine.submit_action(
        action=Action(kind=ActionKind.RAISE, amount=Decimal("10"))
    )
    engine.submit_action(
        action=Action(kind=ActionKind.RAISE, amount=Decimal("20"))
    )

    applied = await _submit_player_action(
        engine=engine,
        action=Action(kind=ActionKind.RAISE, amount=target_amount),
    )

    assert applied.amount == Decimal("80")
    observation = engine.get_observation(seat=Seat.BTN)
    assert observation.public_state.players[2].street_bet == Decimal("80")
    assert observation.public_state.players[2].is_all_in is True


@pytest.mark.asyncio
async def test_player_sizes_flop_bet_and_raise_after_preflop_contributions() -> (
    None
):
    engine = PokerKitGameEngine()
    engine.start_hand(starting_stacks=(Decimal("100"),) * 6)
    for _ in range(6):
        kind = (
            ActionKind.CALL
            if ActionKind.CALL in engine.get_legal_actions().action_kinds
            else ActionKind.CHECK
        )
        engine.submit_action(action=Action(kind=kind))
    observation = engine.get_observation(seat=Seat.SB)
    assert observation.public_state.street is Street.FLOP
    assert observation.public_state.players[4].committed == Decimal("1")
    assert observation.public_state.players[4].street_bet == Decimal("0")

    bet = await _submit_player_action(
        engine=engine,
        action=Action(kind=ActionKind.BET, bet_size=BetSize.POT_50),
    )
    assert bet.amount == Decimal("3")
    raise_seat = engine.acting_seat
    raise_action = await _submit_player_action(
        engine=engine,
        action=Action(kind=ActionKind.RAISE, bet_size=BetSize.POT_50),
    )

    assert raise_action.amount == Decimal("9")
    observation = engine.get_observation(seat=Seat.UTG)
    actor = next(
        player
        for player in observation.public_state.players
        if player.seat == raise_seat
    )
    assert actor.street_bet == Decimal("9")
    assert actor.committed == Decimal("10")
