# Copyright (c) 2026 YourIndependence. All rights reserved.

"""Run fixed-opponent evaluation in an isolated process."""

import asyncio
import sys
from pathlib import Path
from typing import Annotated

import typer


app = typer.Typer(invoke_without_command=True)


async def _evaluate(
    *,
    checkpoint: Path,
    opponent: Path | None,
    hands: int,
    seed: int,
) -> str:
    args = [
        sys.executable,
        "-m",
        "poker.cli._evaluate_worker",
        str(checkpoint),
        str(hands),
        str(seed),
    ]
    if opponent is not None:
        args.append(str(opponent))
    process = await asyncio.create_subprocess_exec(
        *args, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE
    )
    stdout, stderr = await process.communicate()
    if process.returncode:
        raise ValueError(stderr.decode("utf-8", errors="replace").strip())
    return stdout.decode("utf-8").strip()


@app.callback()
def evaluate(
    *,
    checkpoint: Annotated[Path, typer.Option()],
    opponent: Annotated[
        Path | None,
        typer.Option(
            help="Frozen opponent checkpoint; omit for fixed random opponents."
        ),
    ] = None,
    hands: Annotated[int, typer.Option(min=1)] = 600,
    seed: Annotated[int, typer.Option(min=0, max=2**56 - 1)] = 0,
) -> None:
    """Evaluate a checkpoint against five fixed random or frozen players."""
    try:
        typer.echo(
            asyncio.run(
                _evaluate(
                    checkpoint=checkpoint,
                    opponent=opponent,
                    hands=hands,
                    seed=seed,
                )
            )
        )
    except (ValueError, OSError) as exc:
        raise typer.BadParameter(str(exc)) from exc
