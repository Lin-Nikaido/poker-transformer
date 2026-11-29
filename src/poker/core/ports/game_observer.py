# Copyright (c) 2026 YourIndependence. All rights reserved.
#
# This software is the confidential and proprietary information of
# YourIndependence. Unauthorized copying, distribution,
# modification, or use outside the organization is strictly prohibited.
#
# For internal use only.
# developer team.
"""An observation boundary for recording applied player decisions."""

from abc import ABC
from abc import abstractmethod

from poker.core.types.actions import Action
from poker.core.types.decisions import DecisionRequest
from poker.core.types.decisions import PlayerDecision


class BaseGameObserver(ABC):
    """Receive player-local decision records for uses such as training."""

    @abstractmethod
    async def on_decision(
        self,
        *,
        request: DecisionRequest,
        decision: PlayerDecision,
        applied_action: Action,
    ) -> None:
        """Record the decision context, selected action, and applied action."""
        ...
