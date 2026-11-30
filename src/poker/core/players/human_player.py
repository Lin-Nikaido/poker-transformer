# Copyright (c) 2026 YourIndependence. All rights reserved.
#
# This software is the confidential and proprietary information of
# YourIndependence. Unauthorized copying, distribution,
# modification, or use outside the organization is strictly prohibited.
#
# For internal use only.
# developer team.
"""Human decision behavior with injected asynchronous input."""

from uuid import UUID

from poker.core.actions.action_source import BaseActionSource
from poker.core.players.base_player import BasePlayer
from poker.core.types.decisions import DecisionRequest
from poker.core.types.decisions import PlayerDecision


class HumanPlayer(BasePlayer):
    """A player whose decisions come from an input adapter."""

    def __init__(
        self,
        *,
        action_source: BaseActionSource,
        player_id: UUID | None = None,
    ) -> None:
        super().__init__(player_id=player_id)
        self.action_source = action_source

    async def _select_action_impl(
        self,
        *,
        request: DecisionRequest,
    ) -> PlayerDecision:
        """Delegate human input through the asynchronous boundary."""
        return PlayerDecision(
            action=await self.action_source.read_action(request=request),
        )
