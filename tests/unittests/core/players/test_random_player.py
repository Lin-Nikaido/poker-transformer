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

from poker.core.players.random_player import DEFAULT_ACTION_WEIGHTS
from poker.core.players.random_player import RandomPlayer
from poker.core.types.actions import ActionKind
from poker.core.types.primitives import Street
from tests.mockups.models import make_request


@pytest.mark.asyncio
async def test_default_action_weights_are_independent_per_player() -> None:
    with patch.dict(
        DEFAULT_ACTION_WEIGHTS[Street.PREFLOP],
        {ActionKind.FOLD: 1.0, ActionKind.CALL: 0.0},
    ):
        first = RandomPlayer(seed=1)
        second = RandomPlayer(seed=1)
        first._action_weights[Street.PREFLOP][ActionKind.FOLD] = 0.0
        first._action_weights[Street.PREFLOP][ActionKind.CALL] = 1.0
        request = make_request(
            legal_kinds=(ActionKind.FOLD, ActionKind.CALL)
        ).model_copy(update={"player_id": second.player_id})
        assert (
            await second.select_action(request=request)
        ).action.kind is ActionKind.FOLD


@pytest.mark.asyncio
async def test_action_weights_are_independent_of_caller() -> None:
    weights = {Street.PREFLOP: {ActionKind.FOLD: 1.0, ActionKind.CALL: 0.0}}
    player = RandomPlayer(action_weights=weights)
    weights[Street.PREFLOP][ActionKind.FOLD] = 0.0
    weights[Street.PREFLOP][ActionKind.CALL] = 1.0
    request = make_request(
        legal_kinds=(ActionKind.FOLD, ActionKind.CALL)
    ).model_copy(update={"player_id": player.player_id})
    assert (
        await player.select_action(request=request)
    ).action.kind is ActionKind.FOLD


@pytest.mark.asyncio
async def test_random_player_selects_legal_action_and_resolves_bet() -> None:
    player = RandomPlayer(seed=42)
    request = make_request(legal_kinds=(ActionKind.RAISE,)).model_copy(
        update={"player_id": player.player_id}
    )
    decision = await player.select_action(request=request)
    assert decision.action.kind is ActionKind.RAISE
    assert decision.action.amount is not None
    assert (
        request.legal_actions.minimum_bet_or_raise_to
        <= decision.action.amount
        <= request.legal_actions.maximum_bet_or_raise_to
    )
    assert decision.action.bet_size is None


@pytest.mark.asyncio
async def test_random_player_rejects_request_for_another_player() -> None:
    player = RandomPlayer(seed=42)
    request = make_request(legal_kinds=(ActionKind.FOLD,))
    with pytest.raises(ValueError, match="another player"):
        await player.select_action(request=request)


@pytest.mark.asyncio
async def test_random_player_normalizes_only_legal_action_weights() -> None:
    player = RandomPlayer(
        seed=17,
        action_weights={
            Street.PREFLOP: {
                ActionKind.FOLD: 70,
                ActionKind.CALL: 10,
                ActionKind.RAISE: 20,
                ActionKind.BET: 10000,
            }
        },
    )
    request = make_request(
        legal_kinds=(ActionKind.FOLD, ActionKind.CALL, ActionKind.RAISE)
    ).model_copy(update={"player_id": player.player_id})
    counts = dict.fromkeys(request.legal_actions.action_kinds, 0)
    for _ in range(3000):
        decision = await player.select_action(request=request)
        counts[decision.action.kind] += 1
    assert 0.67 < counts[ActionKind.FOLD] / 3000 < 0.73
    assert 0.08 < counts[ActionKind.CALL] / 3000 < 0.12
    assert 0.18 < counts[ActionKind.RAISE] / 3000 < 0.22


@pytest.mark.asyncio
async def test_random_player_folds_when_zero_legal_weights() -> None:
    player = RandomPlayer(
        action_weights={Street.PREFLOP: {ActionKind.RAISE: 20}}
    )
    request = make_request(legal_kinds=(ActionKind.FOLD,)).model_copy(
        update={"player_id": player.player_id}
    )
    assert (
        await player.select_action(request=request)
    ).action.kind is ActionKind.FOLD


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("legal_kinds", "expected"),
    [
        (
            (ActionKind.CHECK, ActionKind.FOLD, ActionKind.RAISE),
            ActionKind.CHECK,
        ),
        (
            (ActionKind.FOLD, ActionKind.CALL, ActionKind.RAISE),
            ActionKind.FOLD,
        ),
        ((ActionKind.CALL, ActionKind.RAISE), ActionKind.CALL),
        ((ActionKind.RAISE,), ActionKind.RAISE),
    ],
)
async def test_zero_weights_choose_most_passive_legal_action(
    legal_kinds: tuple[ActionKind, ...],
    expected: ActionKind,
) -> None:
    player = RandomPlayer(action_weights={Street.PREFLOP: {}})
    request = make_request(legal_kinds=legal_kinds).model_copy(
        update={"player_id": player.player_id}
    )
    decision = await player.select_action(request=request)
    assert decision.action.kind is expected
    if expected is ActionKind.RAISE:
        assert (
            decision.action.amount
            == request.legal_actions.minimum_bet_or_raise_to
        )
