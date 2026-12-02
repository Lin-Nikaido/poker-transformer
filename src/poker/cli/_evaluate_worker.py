# Copyright (c) 2026 YourIndependence. All rights reserved.

"""Isolated process boundary for match evaluation."""

import asyncio
import json
import sys
from pathlib import Path

from poker.core.encoding.observation_encoder import ObservationEncoder
from poker.core.learning.match_evaluator import MatchEvaluator
from poker.core.models.poker_transformer import PokerTransformer
from poker.core.players.model_player import ModelPlayer
from poker.core.players.random_player import RandomPlayer
from poker.core.types.rollout import CollectionSeeds
from poker.infrastructure.checkpoint.file_checkpoint_store import (
    FileCheckpointStore,
)
from poker.infrastructure.game_engine.pokerkit_engine import PokerKitGameEngine


async def _run(
    checkpoint: Path,
    hands: int,
    seed: int,
    opponent: Path | None,
) -> str:
    seeds = CollectionSeeds(root=seed)
    saved = await FileCheckpointStore(path=checkpoint).load()
    model = PokerTransformer()
    model.load_state_dict(saved.model)
    model.eval()
    encoder = ObservationEncoder()
    learner = ModelPlayer(
        model=model,
        encoder=encoder,
        seed=seeds.evaluation_player(index=0),
        policy_version=str(saved.epoch),
    )
    if opponent is None:
        opponents = tuple(
            RandomPlayer(seed=seeds.evaluation_player(index=i))
            for i in range(1, 6)
        )
    else:
        frozen = await FileCheckpointStore(path=opponent).load()
        opponent_model = PokerTransformer()
        opponent_model.load_state_dict(frozen.model)
        opponent_model.eval()
        opponents = tuple(
            ModelPlayer(
                model=opponent_model,
                encoder=encoder,
                seed=seeds.evaluation_player(index=i),
                policy_version=str(frozen.epoch),
            )
            for i in range(1, 6)
        )
    result = await MatchEvaluator(
        learner=learner,
        opponents=opponents,
        engine=PokerKitGameEngine(seed=seeds.evaluation_engine),
        seat_seed=seeds.evaluation_seat,
    ).evaluate(hands=hands)
    return json.dumps(
        {
            "checkpoint": str(checkpoint),
            "opponent": str(opponent) if opponent else "random",
            "seed": seed,
            **result.model_dump(),
        }
    )


def main() -> None:
    """Execute a single evaluation in this process."""
    args = sys.argv[1:]
    print(
        asyncio.run(
            _run(
                Path(args[0]),
                int(args[1]),
                int(args[2]),
                Path(args[3]) if len(args) > 3 else None,
            )
        )
    )


if __name__ == "__main__":
    main()
