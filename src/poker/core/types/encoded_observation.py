# Copyright (c) 2026 YourIndependence. All rights reserved.
#
# This software is the confidential and proprietary information of
# YourIndependence. Unauthorized copying, distribution,
# modification, or use outside the organization is strictly prohibited.
#
# For internal use only.
# developer team.
"""Fixed-width action vectors and player observation sequences."""

import torch
from pydantic import BaseModel
from pydantic import ConfigDict
from torch import Tensor


class EncodedAction(BaseModel):
    """One history action or the current decision in a common vector layout."""

    model_config = ConfigDict(frozen=True, arbitrary_types_allowed=True)

    cards: Tensor
    position: Tensor
    street: Tensor
    pot: Tensor
    stacks: Tensor
    folded: Tensor
    all_in: Tensor
    action: Tensor
    amount: Tensor

    @property
    def vector(self) -> Tensor:
        """Return the 243 features in model input order."""
        return torch.cat(
            (
                self.cards,
                self.position,
                self.street,
                self.pot,
                self.stacks,
                self.folded,
                self.all_in,
                self.action,
                self.amount,
            )
        )


class EncodedObservation(BaseModel):
    """Chronological action vectors and a validity mask."""

    model_config = ConfigDict(frozen=True, arbitrary_types_allowed=True)

    matrix: Tensor
    mask: Tensor
