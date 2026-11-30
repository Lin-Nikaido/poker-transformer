# Copyright (c) 2026 YourIndependence. All rights reserved.
#
# This software is the confidential and proprietary information of
# YourIndependence. Unauthorized copying, distribution,
# modification, or use outside the organization is strictly prohibited.
#
# For internal use only.
# developer team.
"""The model-input boundary shared by inference and future training."""

from abc import ABC
from abc import abstractmethod

from poker.core.types.encoded_observation import EncodedObservation
from poker.core.types.table import PlayerObservation


class BaseObservationEncoder(ABC):
    """Convert a player-safe observation into model inputs."""

    @abstractmethod
    def encode(
        self,
        *,
        observation: PlayerObservation,
    ) -> EncodedObservation:
        """Encode observable information without external I/O."""
        ...
