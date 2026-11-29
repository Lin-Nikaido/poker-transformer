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
import torch

from poker.core.actions.action_options import get_action_options
from poker.core.players.base_player import BasePlayer
from poker.core.players.human_player import HumanPlayer
from poker.core.players.model_player import ModelPlayer
from poker.core.types.actions import Action
from poker.core.types.actions import ActionKind
from tests.mockups.console import MockActionSource
from tests.mockups.ids import mock_uuid
from tests.mockups.models import MockEncoder
from tests.mockups.models import MockModel
from tests.mockups.models import make_request


@pytest.mark.parametrize("player_type", (HumanPlayer, ModelPlayer))
@pytest.mark.parametrize(
    ("action_index", "action"), tuple(enumerate(get_action_options()))
)
@pytest.mark.asyncio
async def test_select_action_preserves_request(
    player_type: type[BasePlayer],
    action_index: int,
    action: Action,
    mock_encoder: MockEncoder,
) -> None:
    player: BasePlayer
    if player_type is HumanPlayer:
        player = HumanPlayer(
            player_id=mock_uuid(1),
            action_source=MockActionSource(action=action),
        )
    else:
        model = MockModel()
        with torch.no_grad():
            model.logits.fill_(-1000)
            model.logits[action_index] = 0
        player = ModelPlayer(
            player_id=mock_uuid(1),
            model=model,
            encoder=mock_encoder,
            seed=7,
        )
    request = make_request(legal_kinds=(action.kind,))
    if action.kind is ActionKind.BET:
        request.observation.public_state.pot = Decimal("6")
        for other in request.observation.public_state.players:
            other.street_bet = Decimal("0")
    original_request = request.model_dump()

    decision = await player.select_action(request=request)

    assert decision.action.kind is action.kind
    if player_type is ModelPlayer:
        assert decision.policy_trace is not None
        assert decision.policy_trace.action_index == action_index
    assert request.model_dump() == original_request
