# Copyright (c) 2026 YourIndependence. All rights reserved.
#
# This software is the confidential and proprietary information of
# YourIndependence. Unauthorized copying, distribution,
# modification, or use outside the organization is strictly prohibited.
#
# For internal use only.
# developer team.
"""In-memory storage for player-local decisions."""

from dataclasses import dataclass

from poker.core.ports.game_observer import BaseGameObserver
from poker.core.types.actions import Action
from poker.core.types.decisions import DecisionRequest
from poker.core.types.decisions import PlayerDecision
from poker.core.types.game import HandResult


@dataclass(frozen=True, slots=True, kw_only=True)
class DecisionRecord:
    """One decision and the action applied by the engine."""

    request: DecisionRequest
    decision: PlayerDecision
    applied_action: Action


class InMemoryObserver(BaseGameObserver):
    """Snapshot decisions in notification order for the lifetime of this instance."""

    def __init__(self) -> None:
        self._records: list[DecisionRecord] = []
        self._hand_results: list[HandResult] = []

    @property
    def hand_results(self) -> tuple[HandResult, ...]:
        """Return the recorded completed hands."""
        return tuple(self._hand_results)

    async def on_hand_end(
        self,
        *,
        result: HandResult,
    ) -> None:
        """Store a snapshot of the completed hand."""
        self._hand_results.append(result.model_copy(deep=True))

    @property
    def records(self) -> tuple[DecisionRecord, ...]:
        """Return the recorded decisions in notification order."""
        return tuple(self._records)

    async def on_decision(
        self,
        *,
        request: DecisionRequest,
        decision: PlayerDecision,
        applied_action: Action,
    ) -> None:
        """Store a snapshot of the decision and the applied action."""
        self._records.append(
            DecisionRecord(
                request=request.model_copy(deep=True),
                decision=decision.model_copy(deep=True),
                applied_action=applied_action.model_copy(deep=True),
            )
        )
