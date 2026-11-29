# Copyright (c) 2026 YourIndependence. All rights reserved.
#
# This software is the confidential and proprietary information of
# YourIndependence. Unauthorized copying, distribution,
# modification, or use outside the organization is strictly prohibited.
#
# For internal use only.
# developer team.
"""Random decisions for a seated player."""

from random import Random
from uuid import UUID

from poker.core.actions.action_options import get_action_mask
from poker.core.actions.action_options import get_action_options
from poker.core.players.base_player import BasePlayer
from poker.core.types.decisions import DecisionRequest
from poker.core.types.decisions import PlayerDecision


class RandomPlayer(BasePlayer):
    """Select uniformly among available action options."""

    def __init__(
        self,
        *,
        seed: int | None = None,
        player_id: UUID | None = None,
    ) -> None:
        super().__init__(player_id=player_id)
        self._random = Random(seed)

    async def _select_action_impl(
        self,
        *,
        request: DecisionRequest,
    ) -> PlayerDecision:
        options = tuple(
            action
            for action, allowed in zip(
                get_action_options(),
                get_action_mask(legal_actions=request.legal_actions),
                strict=True,
            )
            if allowed
        )
        if not options:
            raise ValueError(
                "A random decision requires at least one legal action"
            )
        return PlayerDecision(action=self._random.choice(options))
