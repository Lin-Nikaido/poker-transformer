# Copyright (c) 2026 YourIndependence. All rights reserved.
#
# This software is the confidential and proprietary information of
# YourIndependence. Unauthorized copying, distribution,
# modification, or use outside the organization is strictly prohibited.
#
# For internal use only.
# developer team.
import pytest

from poker.core.players.human_player import HumanPlayer
from poker.core.types.actions import ActionKind
from tests.mockups.console import MockActionSource
from tests.mockups.ids import mock_uuid
from tests.mockups.models import make_request


@pytest.mark.asyncio
async def test_human_player_awaits_injected_input_without_model_trace(
    mock_action_source: MockActionSource,
) -> None:
    source = mock_action_source
    player = HumanPlayer(player_id=mock_uuid(1), action_source=source)
    request = make_request(legal_kinds=(ActionKind.CALL,))

    decision = await player.select_action(request=request)

    assert source.requests == [request]
    assert decision.action.kind is ActionKind.CALL
    assert decision.policy_trace is None
