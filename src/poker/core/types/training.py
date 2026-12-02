# Copyright (c) 2026 YourIndependence. All rights reserved.

"""Training progress and random stream types."""

from typing import Literal

from pydantic import AliasChoices
from pydantic import BaseModel
from pydantic import ConfigDict
from pydantic import Field
from torch import Tensor


RandomState = tuple[int, tuple[int, ...], float | None]


class EpochResult(BaseModel):
    """Recorded outcomes of one learning epoch."""

    epoch: int
    policy_version: str
    episodes: int
    mean_reward: float
    decisions: int
    policy_loss: float
    value_loss: float
    entropy: float

    model_config = ConfigDict(frozen=True, allow_inf_nan=False, extra="forbid")


class CollectionState(BaseModel):
    """Collection progress and independent sampler states."""

    model_config = ConfigDict(
        frozen=True, arbitrary_types_allowed=True, extra="forbid"
    )

    seat_seed: int
    engine_seed: int | None
    episode_count: int = Field(ge=0)
    seat_random: RandomState
    engine_random: RandomState
    player_random: tuple[RandomState | Tensor, ...] = Field(
        min_length=6, max_length=6
    )


class PpoConfig(BaseModel):
    """Configuration used to create the optimizer and PPO updates."""

    model_config = ConfigDict(frozen=True, allow_inf_nan=False, extra="forbid")

    learning_rate: float = Field(gt=0)
    clip: float = Field(gt=0, lt=1)
    value_coefficient: float = Field(ge=0)
    entropy_coefficient: float = Field(ge=0)
    update_epochs: int = Field(gt=0)
    batch_size: int | None = Field(default=None, gt=0)


class TrainingCheckpoint(BaseModel):
    """Complete state needed to resume training after an epoch."""

    model_config = ConfigDict(
        frozen=True, arbitrary_types_allowed=True, extra="forbid"
    )

    format_version: Literal[1] = 1
    epoch: int = Field(ge=1)
    root_seed: int = Field(ge=0, lt=2**56)
    model: dict[str, Tensor]
    opponent_model: dict[str, Tensor]
    opponent_version: str
    # PyTorch owns the optimizer state schema and may change its nested values.
    optimizer: dict[str, object]
    ppo_config: PpoConfig
    collection: CollectionState
    torch_rng: Tensor
    python_rng: RandomState
    history: tuple[EpochResult, ...]
    rollout_size: int = Field(
        gt=0, validation_alias=AliasChoices("rollout_size", "episode_count")
    )
