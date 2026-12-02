# Copyright (c) 2026 YourIndependence. All rights reserved.

"""Training progress and random stream types."""

from dataclasses import dataclass


RandomState = tuple[int, tuple[int, ...], float | None]


@dataclass(frozen=True)
class EpochResult:
    """Recorded outcomes of one learning epoch."""

    epoch: int
    policy_version: str
    episodes: int
    mean_reward: float
    decisions: int
    policy_loss: float
    value_loss: float
    entropy: float
