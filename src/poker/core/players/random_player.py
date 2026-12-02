# Copyright (c) 2026 YourIndependence. All rights reserved.
#
# This software is the confidential and proprietary information of
# YourIndependence. Unauthorized copying, distribution,
# modification, or use outside the organization is strictly prohibited.
#
# For internal use only.
# developer team.
"""Random decisions for a seated player."""

import copy
from math import isfinite
from random import Random
from uuid import UUID

from poker.core.players.base_player import BasePlayer
from poker.core.types.actions import Action
from poker.core.types.actions import ActionKind
from poker.core.types.actions import BetSize
from poker.core.types.decisions import DecisionRequest
from poker.core.types.decisions import PlayerDecision
from poker.core.types.primitives import Street
from poker.core.types.training import RandomState


DEFAULT_ACTION_WEIGHTS = {
    Street.PREFLOP: {
        ActionKind.CHECK: 10.0,
        ActionKind.FOLD: 7.0,
        ActionKind.CALL: 1.0,
        ActionKind.BET: 0,
        ActionKind.RAISE: 1.0,
    },
    Street.FLOP: {
        ActionKind.CHECK: 6.0,
        ActionKind.FOLD: 6.0,
        ActionKind.CALL: 4.0,
        ActionKind.BET: 2.0,
        ActionKind.RAISE: 1.0,
    },
    Street.TURN: {
        ActionKind.CHECK: 6.0,
        ActionKind.FOLD: 6.0,
        ActionKind.CALL: 4.0,
        ActionKind.BET: 2.0,
        ActionKind.RAISE: 1.0,
    },
    Street.RIVER: {
        ActionKind.CHECK: 6.0,
        ActionKind.FOLD: 6.0,
        ActionKind.CALL: 4.0,
        ActionKind.BET: 2.0,
        ActionKind.RAISE: 1.0,
    },
}


class RandomPlayer(BasePlayer):
    """Select legal actions using street-specific weights."""

    def __init__(
        self,
        *,
        seed: int | None = None,
        player_id: UUID | None = None,
        action_weights: dict[Street, dict[ActionKind, float]] | None = None,
    ) -> None:
        super().__init__(player_id=player_id)
        self._random = Random(seed)
        if action_weights is None:
            self._action_weights = copy.deepcopy(DEFAULT_ACTION_WEIGHTS)
        else:
            self._action_weights = copy.deepcopy(action_weights)

    def random_state(self) -> RandomState:
        """Return the action sampler state."""
        return self._random.getstate()

    def restore_random_state(
        self,
        *,
        state: RandomState,
    ) -> None:
        """Restore the action sampler state."""
        self._random.setstate(state)

    async def _select_action_impl(
        self,
        *,
        request: DecisionRequest,
    ) -> PlayerDecision:
        kinds = request.legal_actions.action_kinds
        if not kinds:
            raise ValueError(
                "A random decision requires at least one legal action"
            )
        street_weights = self._action_weights.get(
            request.observation.public_state.street
        )
        weights = [
            1.0 if street_weights is None else street_weights.get(kind, 0.0)
            for kind in kinds
        ]
        if any(not isfinite(weight) or weight < 0 for weight in weights):
            raise ValueError("Action weights must be finite and nonnegative")
        if not any(weights):
            for kind in (
                ActionKind.CHECK,
                ActionKind.FOLD,
                ActionKind.CALL,
                ActionKind.BET,
                ActionKind.RAISE,
            ):
                if kind in kinds:
                    if kind in (ActionKind.BET, ActionKind.RAISE):
                        return PlayerDecision(
                            action=Action(kind=kind, bet_size=BetSize.POT_20)
                        )
                    return PlayerDecision(action=Action(kind=kind))
        maximum = max(weights)
        kind = self._random.choices(
            kinds, weights=[weight / maximum for weight in weights], k=1
        )[0]
        if kind in (ActionKind.BET, ActionKind.RAISE):
            return PlayerDecision(
                action=Action(
                    kind=kind, bet_size=self._random.choice(tuple(BetSize))
                )
            )
        return PlayerDecision(action=Action(kind=kind))
