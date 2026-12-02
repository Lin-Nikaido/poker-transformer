# Copyright (c) 2026 YourIndependence. All rights reserved.

import random

import pytest
import torch
from pydantic import ValidationError

from poker.application.learning.learn_usecase import learn_epoch_usecase
from poker.application.learning.learn_usecase import resume_learning_usecase
from poker.core.encoding.observation_encoder import ObservationEncoder
from poker.core.learning.ppo_updater import PpoUpdater
from poker.core.learning.self_play_trainer import SelfPlayTrainer
from poker.core.models.poker_transformer import PokerTransformer
from poker.core.players.model_player import ModelPlayer
from poker.core.players.random_player import RandomPlayer
from poker.core.types.rollout import CollectionSeeds
from poker.core.types.training import TrainingCheckpoint
from poker.infrastructure.checkpoint.file_checkpoint_store import (
    FileCheckpointStore,
)
from poker.infrastructure.game_engine.pokerkit_engine import PokerKitGameEngine


def make_training() -> tuple[SelfPlayTrainer, PpoUpdater]:
    torch.manual_seed(10)
    seeds = CollectionSeeds(root=7)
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
    return trainer, PpoUpdater(model=model, encoder=encoder, batch_size=1)


@pytest.mark.asyncio
async def test_resume_matches_uninterrupted_training(tmp_path) -> None:
    trainer, updater = make_training()
    store = FileCheckpointStore(path=tmp_path / "training.pt")
    seeds = CollectionSeeds(root=7)
    await learn_epoch_usecase(
        trainer=trainer,
        updater=updater,
        seeds=seeds,
        epoch=0,
        rollout_size=2,
        store=store,
    )
    frozen = trainer.opponents[0].model
    before = {
        name: value.clone() for name, value in frozen.state_dict().items()
    }
    expected = await learn_epoch_usecase(
        trainer=trainer,
        updater=updater,
        seeds=seeds,
        epoch=1,
        rollout_size=2,
        store=store,
    )
    saved = await store.load()
    assert isinstance(saved, TrainingCheckpoint)
    with pytest.raises(ValidationError):
        TrainingCheckpoint.model_validate(saved.model_dump() | {"epoch": 0})
    assert len(saved.history) == 2
    assert saved.opponent_version == "1"
    for name, value in frozen.state_dict().items():
        torch.testing.assert_close(value, before[name])
    # Replay from the first epoch's checkpoint in a separate file.
    replay_trainer, replay_updater = make_training()
    first_store = FileCheckpointStore(path=tmp_path / "first.pt")
    initial_trainer, initial_updater = make_training()
    await learn_epoch_usecase(
        trainer=initial_trainer,
        updater=initial_updater,
        seeds=seeds,
        epoch=0,
        rollout_size=2,
        store=first_store,
    )
    checkpoint = await resume_learning_usecase(
        trainer=replay_trainer,
        updater=replay_updater,
        seeds=seeds,
        store=first_store,
    )
    assert checkpoint.epoch == 1
    assert random.getstate() == checkpoint.python_rng
    torch.testing.assert_close(torch.get_rng_state(), checkpoint.torch_rng)
    actual = await learn_epoch_usecase(
        trainer=replay_trainer,
        updater=replay_updater,
        seeds=seeds,
        epoch=1,
        rollout_size=2,
        store=first_store,
    )
    assert actual == expected
    for a, b in zip(
        updater.model.parameters(),
        replay_updater.model.parameters(),
        strict=True,
    ):
        torch.testing.assert_close(a, b, rtol=0, atol=0)
    assert (
        updater.optimizer.state_dict()["param_groups"]
        == replay_updater.optimizer.state_dict()["param_groups"]
    )
