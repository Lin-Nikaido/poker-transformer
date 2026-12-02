# Copyright (c) 2026 YourIndependence. All rights reserved.

"""Asynchronous training checkpoint storage boundary."""

from abc import ABC
from abc import abstractmethod

from poker.core.types.training import TrainingCheckpoint


class BaseCheckpointStore(ABC):
    """Store and retrieve a training checkpoint."""

    @abstractmethod
    async def save(
        self,
        *,
        checkpoint: TrainingCheckpoint,
    ) -> None:
        """Persist an epoch-boundary checkpoint."""
        ...

    @abstractmethod
    async def load(self) -> TrainingCheckpoint:
        """Load an epoch-boundary checkpoint."""
        ...
