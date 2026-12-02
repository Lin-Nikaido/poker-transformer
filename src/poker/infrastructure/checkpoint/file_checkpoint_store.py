# Copyright (c) 2026 YourIndependence. All rights reserved.

"""Local asynchronous checkpoint storage."""

import asyncio
import os
import tempfile
from functools import partial
from pathlib import Path

import torch

from poker.core.ports.checkpoint_store import BaseCheckpointStore
from poker.core.types.training import TrainingCheckpoint


class FileCheckpointStore(BaseCheckpointStore):
    """Atomically replace a local training checkpoint."""

    def __init__(
        self,
        *,
        path: Path,
    ) -> None:
        self.path = path

    async def save(
        self,
        *,
        checkpoint: TrainingCheckpoint,
    ) -> None:
        """Write the checkpoint without blocking the event loop."""
        await asyncio.to_thread(self._save, checkpoint=checkpoint)

    def _save(
        self,
        *,
        checkpoint: TrainingCheckpoint,
    ) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        fd, name = tempfile.mkstemp(
            dir=self.path.parent, prefix=self.path.name, suffix=".tmp"
        )
        try:
            with os.fdopen(fd, "wb") as stream:
                torch.save(checkpoint.model_dump(), stream)
            os.replace(name, self.path)
        finally:
            if os.path.exists(name):
                os.unlink(name)

    async def load(self) -> TrainingCheckpoint:
        """Read a restricted tensor-and-primitive checkpoint."""
        load = partial(
            torch.load, f=self.path, map_location="cpu", weights_only=True
        )
        result: object = await asyncio.to_thread(load)
        return TrainingCheckpoint.model_validate(result)
