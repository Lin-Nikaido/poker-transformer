# Copyright (c) 2026 YourIndependence. All rights reserved.

"""Learner-local decisions and completed hand trajectories."""

from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel
from pydantic import ConfigDict

from poker.core.types.actions import Action
from poker.core.types.decisions import DecisionRequest
from poker.core.types.decisions import PlayerDecision


class RolloutDecision(BaseModel):
    """A learner decision with the action applied to the game."""

    model_config = ConfigDict(frozen=True)

    request: DecisionRequest
    decision: PlayerDecision
    applied_action: Action
    action_mask: tuple[bool, ...]


class HandTrajectory(BaseModel):
    """A learner's ordered decisions and terminal reward for one hand."""

    model_config = ConfigDict(frozen=True)

    hand_id: UUID
    player_id: UUID
    decisions: tuple[RolloutDecision, ...]
    terminal_reward: Decimal
