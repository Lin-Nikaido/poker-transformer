# Copyright (c) 2026 YourIndependence. All rights reserved.

"""Learner-local decisions and completed hand trajectories."""

from dataclasses import dataclass
from decimal import Decimal
from typing import Literal
from uuid import UUID

from pydantic import BaseModel
from pydantic import ConfigDict

from poker.core.types.actions import Action
from poker.core.types.decisions import DecisionRequest
from poker.core.types.decisions import PlayerDecision


@dataclass(frozen=True)
class CollectionSeeds:
    """Derive distinct engine seeds for training and fixed evaluation."""

    root: int

    def __post_init__(self) -> None:
        if self.root < 0:
            raise ValueError("The root seed must be nonnegative")

    @property
    def training_engine(self) -> int:
        """Return the training engine seed."""
        return 2 * self.root

    @property
    def evaluation_engine(self) -> int:
        """Return the fixed evaluation engine seed."""
        return 2 * self.root + 1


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
    terminated: Literal[True] = True


class RolloutEpisode(BaseModel):
    """A completed episode in a training collection stream."""

    model_config = ConfigDict(frozen=True)

    index: int
    training_seed: int
    engine_seed: int | None
    learner_seat: int
    trajectory: HandTrajectory
