# Copyright (c) 2026 YourIndependence. All rights reserved.

"""Inspect recorded training metrics."""

import asyncio
from pathlib import Path

import typer

from poker.infrastructure.checkpoint.file_checkpoint_store import (
    FileCheckpointStore,
)


app = typer.Typer(invoke_without_command=True)


@app.callback()
def evaluate(*, checkpoint: Path = typer.Option(...)) -> None:
    """Show training metrics; fixed-opponent evaluation is not yet available."""
    try:
        saved = asyncio.run(FileCheckpointStore(path=checkpoint).load())
        typer.echo("Training metrics only; this is not match evaluation.")
        for result in saved.history:
            typer.echo(result.model_dump_json())
    except (ValueError, OSError) as exc:
        raise typer.BadParameter(str(exc)) from exc
