# Copyright (c) 2026 YourIndependence. All rights reserved.

"""Compose local training dependencies."""

import random

import torch

from poker.core.encoding.observation_encoder import ObservationEncoder
from poker.core.learning.ppo_updater import PpoUpdater
from poker.core.learning.self_play_trainer import SelfPlayTrainer
from poker.core.models.poker_transformer import PokerTransformer
from poker.core.players.model_player import ModelPlayer
from poker.core.players.random_player import RandomPlayer
from poker.core.types.rollout import CollectionSeeds
from poker.core.types.training import PpoConfig
from poker.infrastructure.game_engine.pokerkit_engine import PokerKitGameEngine


def training_components(
    *,
    seeds: CollectionSeeds,
    config: PpoConfig,
) -> tuple[SelfPlayTrainer, PpoUpdater]:
    """Construct reproducibly seeded training components."""
    random.seed(seeds.root)
    torch.manual_seed(seeds.root)
    model = PokerTransformer()
    encoder = ObservationEncoder()
    learner = ModelPlayer(
        model=model,
        encoder=encoder,
        seed=seeds.training_player(index=0),
        policy_version="0",
    )
    trainer = SelfPlayTrainer(
        learner=learner,
        opponents=tuple(
            RandomPlayer(seed=seeds.training_player(index=i))
            for i in range(1, 6)
        ),
        engine=PokerKitGameEngine(seed=seeds.training_engine),
        seat_seed=seeds.training_seat,
    )
    updater = PpoUpdater(model=model, encoder=encoder, **config.model_dump())
    return trainer, updater
