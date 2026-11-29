# Copyright (c) 2026 YourIndependence. All rights reserved.
#
# This software is the confidential and proprietary information of
# YourIndependence. Unauthorized copying, distribution,
# modification, or use outside the organization is strictly prohibited.
#
# For internal use only.
# developer team.
import pytest

from poker.core.players.random_player import RandomPlayer
from poker.core.types.actions import ActionKind
from tests.mockups.models import make_request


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
