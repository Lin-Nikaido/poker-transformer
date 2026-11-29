# Copyright (c) 2026 YourIndependence. All rights reserved.
#
# This software is the confidential and proprietary information of
# YourIndependence. Unauthorized copying, distribution,
# modification, or use outside the organization is strictly prohibited.
#
# For internal use only.
# developer team.
from decimal import Decimal

import pytest

from poker.core.players.base_player import BasePlayer
from poker.core.players.human_player import HumanPlayer
from poker.core.types.actions import Action
from poker.core.types.actions import ActionKind
from poker.core.types.actions import BetSize
from poker.core.types.legal_actions import LegalActions
from poker.core.types.primitives import Seat
from poker.core.types.primitives import Street
from tests.mockups.console import MockActionSource
from tests.mockups.ids import mock_uuid
from tests.mockups.models import make_request


@pytest.mark.asyncio
async def test_preview_bet_matches_player_decision() -> None:
    action = Action(kind=ActionKind.RAISE, bet_size=BetSize.POT_50)
    player = HumanPlayer(
        player_id=mock_uuid(1), action_source=MockActionSource(action=action)
    )
    request = make_request(legal_kinds=(ActionKind.RAISE,))
    preview = BasePlayer.preview_bet_amount(action=action, request=request)
    decision = await player.select_action(request=request)
    assert preview == decision.action.amount == Decimal("2.25")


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
async def test_resolves_pot_fraction_after_call(
    bet_size: BetSize,
    expected_target: Decimal,
) -> None:
    action = Action(kind=ActionKind.RAISE, bet_size=bet_size)
    player = HumanPlayer(
        player_id=mock_uuid(1), action_source=MockActionSource(action=action)
    )
    request = make_request(legal_kinds=(ActionKind.RAISE,))
    original_request = request.model_copy(deep=True)

    decision = await player.select_action(request=request)

    assert decision.action == Action(
        kind=ActionKind.RAISE, amount=expected_target
    )
    assert action.bet_size is bet_size
    assert action.amount is None
    assert request == original_request
    assert decision.policy_trace is None


@pytest.mark.parametrize(
    ("amount", "expected_target"),
    (
        (Decimal("39.99"), Decimal("39.99")),
        (Decimal("40"), Decimal("80")),
        (Decimal("50"), Decimal("80")),
    ),
)
@pytest.mark.asyncio
async def test_half_remaining_stack_threshold(
    amount: Decimal,
    expected_target: Decimal,
) -> None:
    player = HumanPlayer(
        player_id=mock_uuid(1),
        action_source=MockActionSource(
            action=Action(kind=ActionKind.RAISE, amount=amount)
        ),
    )
    request = make_request(legal_kinds=(ActionKind.RAISE,))
    request.observation.public_state.players[0].stack = Decimal("80")
    request.legal_actions.maximum_bet_or_raise_to = Decimal("80")

    decision = await player.select_action(request=request)

    assert decision.action.amount == expected_target


@pytest.mark.parametrize(
    ("bet_size", "expected_target"),
    ((BetSize.POT_20, Decimal("3")), (BetSize.POT_200, Decimal("5"))),
)
@pytest.mark.asyncio
async def test_clamps_size_based_target_to_legal_bounds(
    bet_size: BetSize,
    expected_target: Decimal,
) -> None:
    player = HumanPlayer(
        player_id=mock_uuid(1),
        action_source=MockActionSource(
            action=Action(kind=ActionKind.RAISE, bet_size=bet_size)
        ),
    )
    request = make_request(legal_kinds=(ActionKind.RAISE,))
    request.legal_actions.minimum_bet_or_raise_to = Decimal("3")
    request.legal_actions.maximum_bet_or_raise_to = Decimal("5")

    decision = await player.select_action(request=request)

    assert decision.action.amount == expected_target


@pytest.mark.asyncio
async def test_postflop_raise_uses_street_bets_instead_of_total_commitments() -> (
    None
):
    player = HumanPlayer(
        player_id=mock_uuid(1),
        action_source=MockActionSource(
            action=Action(kind=ActionKind.RAISE, bet_size=BetSize.POT_50)
        ),
    )
    request = make_request(legal_kinds=(ActionKind.RAISE,))
    state = request.observation.public_state
    state.street = Street.FLOP
    state.pot = Decimal("20")
    for other in state.players:
        other.committed = Decimal("10")
        other.street_bet = Decimal("0")
    state.players[0].committed = Decimal("11")
    state.players[0].street_bet = Decimal("1")
    state.players[1].committed = Decimal("14")
    state.players[1].street_bet = Decimal("4")
    state.players[2].committed = Decimal("20")
    state.players[2].is_folded = True
    request.legal_actions.minimum_bet_or_raise_to = Decimal("7")

    decision = await player.select_action(request=request)

    assert decision.action.amount == Decimal("15.5")


@pytest.mark.asyncio
async def test_big_blind_raise_includes_existing_street_bet() -> None:
    player = HumanPlayer(
        player_id=mock_uuid(1),
        action_source=MockActionSource(
            action=Action(kind=ActionKind.RAISE, bet_size=BetSize.POT_50)
        ),
    )
    request = make_request(legal_kinds=(ActionKind.RAISE,))
    request.observation.seat = Seat.BB
    state = request.observation.public_state
    state.current_actor = Seat.BB
    state.pot = Decimal("9.5")
    state.players[0].street_bet = Decimal("3")
    request.legal_actions.minimum_bet_or_raise_to = Decimal("5")

    decision = await player.select_action(request=request)

    assert decision.action.amount == Decimal("8.75")


@pytest.mark.parametrize(
    "kind", (ActionKind.FOLD, ActionKind.CHECK, ActionKind.CALL)
)
@pytest.mark.asyncio
async def test_non_betting_actions_pass_through(kind: ActionKind) -> None:
    action = Action(kind=kind)
    player = HumanPlayer(
        player_id=mock_uuid(1), action_source=MockActionSource(action=action)
    )

    decision = await player.select_action(
        request=make_request(legal_kinds=(kind,))
    )

    assert decision.action is action


@pytest.mark.parametrize(
    ("action", "error"),
    (
        (
            Action(
                kind=ActionKind.RAISE,
                amount=Decimal("3"),
                bet_size=BetSize.POT_80,
            ),
            "either an amount or a bet size",
        ),
        (Action(kind=ActionKind.RAISE), "require a target or bet size"),
    ),
)
@pytest.mark.asyncio
async def test_rejects_ambiguous_or_missing_bet_target(
    action: Action,
    error: str,
) -> None:
    player = HumanPlayer(
        player_id=mock_uuid(1), action_source=MockActionSource(action=action)
    )

    with pytest.raises(ValueError, match=error):
        await player.select_action(
            request=make_request(legal_kinds=(ActionKind.RAISE,))
        )


@pytest.mark.asyncio
async def test_rejects_betting_without_legal_target_bounds() -> None:
    player = HumanPlayer(
        player_id=mock_uuid(1),
        action_source=MockActionSource(
            action=Action(kind=ActionKind.BET, bet_size=BetSize.POT_50)
        ),
    )
    request = make_request(legal_kinds=(ActionKind.BET,))
    request = request.model_copy(
        update={"legal_actions": LegalActions(action_kinds=(ActionKind.BET,))}
    )

    with pytest.raises(ValueError, match="not currently available"):
        await player.select_action(request=request)


@pytest.mark.asyncio
async def test_rejects_another_players_request_before_reading_input(
    mock_action_source: MockActionSource,
) -> None:
    player = HumanPlayer(
        player_id=mock_uuid(2), action_source=mock_action_source
    )

    with pytest.raises(ValueError, match="another player"):
        await player.select_action(
            request=make_request(legal_kinds=(ActionKind.CALL,))
        )

    assert mock_action_source.requests == []
