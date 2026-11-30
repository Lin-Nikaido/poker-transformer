# Copyright (c) 2026 YourIndependence. All rights reserved.

"""Differentiable outputs of the poker model."""

from typing import NamedTuple

from torch import Tensor


class PolicyOutput(NamedTuple):
    """Action scores and the current player's predicted final reward."""

    action_logits: Tensor
    state_value: Tensor
