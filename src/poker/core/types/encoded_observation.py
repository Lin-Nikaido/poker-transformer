# Copyright (c) 2026 YourIndependence. All rights reserved.
#
# This software is the confidential and proprietary information of
# YourIndependence. Unauthorized copying, distribution,
# modification, or use outside the organization is strictly prohibited.
#
# For internal use only.
# developer team.
"""Structured tensors consumed by a poker policy."""

from pydantic import BaseModel
from pydantic import ConfigDict
from torch import Tensor


class EncodedObservation(BaseModel):
    """Categorical, numeric, and mask inputs for one observation."""

    model_config = ConfigDict(frozen=True, arbitrary_types_allowed=True)

    private_cards: Tensor
    community_cards: Tensor
    observer_seat: Tensor
    street: Tensor
    current_actor: Tensor
    pot: Tensor
    hand_complete: Tensor
    stacks: Tensor
    seat_mask: Tensor
    player_amounts: Tensor
    player_flags: Tensor
    shown_cards: Tensor
    blinds: Tensor
    history_categories: Tensor
    history_amounts: Tensor
    history_mask: Tensor
