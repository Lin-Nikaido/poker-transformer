# Copyright (c) 2026 YourIndependence. All rights reserved.

"""Collect learner-local decisions from completed hands."""

from decimal import Decimal
from uuid import UUID

from poker.core.actions.action_options import get_action_mask
from poker.core.ports.game_observer import BaseGameObserver
from poker.core.types.actions import Action
from poker.core.types.decisions import DecisionRequest
from poker.core.types.decisions import PlayerDecision
from poker.core.types.game import HandResult
from poker.core.types.rollout import HandTrajectory
from poker.core.types.rollout import RolloutDecision


class RolloutGameObserver(BaseGameObserver):
    """Collect and finalize trajectories for one learner."""

    def __init__(
        self,
        *,
        learner_id: UUID,
        initial_big_blind: Decimal,
    ) -> None:
        if not initial_big_blind.is_finite() or initial_big_blind <= 0:
            raise ValueError(
                "The initial big blind must be finite and positive"
            )
        self._learner_id = learner_id
        self._initial_big_blind = initial_big_blind
        self._pending: dict[UUID, list[RolloutDecision]] = {}
        self._trajectories: list[HandTrajectory] = []
        self._completed: set[UUID] = set()

    @property
    def trajectories(self) -> tuple[HandTrajectory, ...]:
        """Return independent snapshots of completed trajectories."""
        return tuple(item.model_copy(deep=True) for item in self._trajectories)

    async def on_decision(
        self,
        *,
        request: DecisionRequest,
        decision: PlayerDecision,
        applied_action: Action,
    ) -> None:
        """Record the learner's decision without other players' private data."""
        if request.player_id != self._learner_id:
            return
        if request.hand_id in self._completed:
            raise ValueError("Cannot record a decision for a completed hand")
        decisions = self._pending.setdefault(request.hand_id, [])
        if decisions and request.revision <= decisions[-1].request.revision:
            raise ValueError("Learner decisions must be recorded in order")
        decisions.append(
            RolloutDecision(
                request=request.model_copy(deep=True),
                decision=decision.model_copy(deep=True),
                applied_action=applied_action.model_copy(deep=True),
                action_mask=get_action_mask(
                    legal_actions=request.legal_actions
                ),
            )
        )

    async def on_hand_end(
        self,
        *,
        result: HandResult,
    ) -> None:
        """Attach the learner's terminal chip-profit reward to its decisions."""
        if result.hand_id in self._completed:
            raise ValueError("The hand trajectory is already complete")
        reward = self._calculate_terminal_reward(result=result)
        self._trajectories.append(
            HandTrajectory(
                hand_id=result.hand_id,
                player_id=self._learner_id,
                decisions=tuple(self._pending.pop(result.hand_id, [])),
                terminal_reward=reward,
            )
        )
        self._completed.add(result.hand_id)

    def _calculate_terminal_reward(
        self,
        *,
        result: HandResult,
    ) -> Decimal:
        for player in result.players:
            if player.player_id == self._learner_id:
                return player.net_profit / self._initial_big_blind
        raise ValueError("The learner did not participate in this hand")
