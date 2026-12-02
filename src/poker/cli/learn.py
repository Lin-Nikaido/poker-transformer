# Copyright (c) 2026 YourIndependence. All rights reserved.

"""Train or resume a local model."""

import asyncio
from pathlib import Path

import typer

from poker.application.learning.learn_usecase import learn_epoch_usecase
from poker.application.learning.learn_usecase import resume_learning_usecase
from poker.cli._training import training_components
from poker.core.types.rollout import CollectionSeeds
from poker.core.types.training import PpoConfig
from poker.infrastructure.checkpoint.file_checkpoint_store import (
    FileCheckpointStore,
)


app = typer.Typer(invoke_without_command=True)


async def _learn(
    *,
    path: Path,
    seed: int,
    epoch: int,
    rollout_size: int,
    batch_size: int | None,
    resume: bool,
) -> None:
    store = FileCheckpointStore(path=path)
    checkpoint = await store.load() if resume else None
    if checkpoint:
        seed = checkpoint.root_seed
        rollout_size = checkpoint.rollout_size
        config = checkpoint.ppo_config
    else:
        if await asyncio.to_thread(path.exists):
            raise ValueError("Checkpoint already exists; use --resume")
        config = PpoConfig(
            learning_rate=0.0003,
            clip=0.2,
            value_coefficient=0.5,
            entropy_coefficient=0.01,
            update_epochs=1,
            batch_size=batch_size,
        )
    seeds = CollectionSeeds(root=seed)
    trainer, updater = training_components(seeds=seeds, config=config)
    start = 0
    if checkpoint:
        start = (
            await resume_learning_usecase(
                trainer=trainer, updater=updater, seeds=seeds, store=store
            )
        ).epoch
    for epoch_index in range(start, start + epoch):
        result = await learn_epoch_usecase(
            trainer=trainer,
            updater=updater,
            seeds=seeds,
            epoch=epoch_index,
            rollout_size=rollout_size,
            store=store,
        )
        typer.echo(result.model_dump_json())


@app.callback()
def learn(
    *,
    checkpoint: Path = typer.Option(...),
    seed: int = typer.Option(0, min=0, max=2**56 - 1),
    epoch: int = typer.Option(
        1,
        "--epoch",
        "--epochs",
        min=1,
        help="Number of collection and update rounds.",
    ),
    rollout_size: int = typer.Option(
        2,
        "--rollout-size",
        "--episodes",
        min=1,
        help="Hands collected per round.",
    ),
    batch_size: int | None = typer.Option(
        None,
        "--batch-size",
        min=1,
        help="Maximum decisions per optimizer step.",
    ),
    resume: bool = False,
) -> None:
    """Run additional epochs, saving at each epoch boundary."""
    try:
        asyncio.run(
            _learn(
                path=checkpoint,
                seed=seed,
                epoch=epoch,
                rollout_size=rollout_size,
                batch_size=batch_size,
                resume=resume,
            )
        )
    except (ValueError, OSError) as exc:
        raise typer.BadParameter(str(exc)) from exc
