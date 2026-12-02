# Copyright (c) 2026 YourIndependence. All rights reserved.

"""Asynchronous training checkpoint storage boundary."""

from abc import ABC
from abc import abstractmethod


class BaseCheckpointStore(ABC):
    """Store and retrieve a training checkpoint."""

    @abstractmethod
    async def save(
        self,
        *,
        checkpoint: dict[str, object],
    ) -> None:
        """Persist an epoch-boundary checkpoint."""
        ...

    @abstractmethod
    async def load(self) -> dict[str, object]:
        """Load an epoch-boundary checkpoint."""
        ...
