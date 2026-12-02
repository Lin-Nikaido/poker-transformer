# Copyright (c) 2026 YourIndependence. All rights reserved.

"""Sample a legal decision from a saved model."""

import asyncio
from pathlib import Path

import typer

from poker.core.encoding.observation_encoder import ObservationEncoder
from poker.core.models.poker_transformer import PokerTransformer
from poker.core.players.model_player import ModelPlayer
from poker.core.types.decisions import DecisionRequest
from poker.infrastructure.checkpoint.file_checkpoint_store import (
    FileCheckpointStore,
)


app = typer.Typer(invoke_without_command=True)


async def _infer(
    *,
    checkpoint: Path,
    request_path: Path,
    seed: int,
) -> str:
    saved = await FileCheckpointStore(path=checkpoint).load()
    request = DecisionRequest.model_validate_json(
        await asyncio.to_thread(request_path.read_text, encoding="utf-8")
    )
    model = PokerTransformer()
    model.load_state_dict(saved.model)
    model.eval()
    player = ModelPlayer(
        player_id=request.player_id,
        model=model,
        encoder=ObservationEncoder(),
        seed=seed,
        policy_version=str(saved.epoch),
    )
    return (await player.select_action(request=request)).model_dump_json(
        by_alias=True
    )


@app.callback()
def infer(
    *,
    checkpoint: Path = typer.Option(...),
    request: Path = typer.Option(...),
    seed: int = 0,
) -> None:
    """Read a DecisionRequest JSON file and print a PlayerDecision JSON."""
    try:
        typer.echo(
            asyncio.run(
                _infer(checkpoint=checkpoint, request_path=request, seed=seed)
            )
        )
    except (ValueError, OSError) as exc:
        raise typer.BadParameter(str(exc)) from exc
