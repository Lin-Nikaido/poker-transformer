# Copyright (c) 2026 YourIndependence. All rights reserved.

from unittest.mock import AsyncMock
from unittest.mock import patch

import pytest

from poker.application.learning.learn_usecase import learn_epoch_usecase
from poker.application.learning.learn_usecase import resume_learning_usecase
from poker.core.encoding.observation_encoder import ObservationEncoder
from poker.core.learning.ppo_updater import PpoUpdater
from poker.core.learning.self_play_trainer import SelfPlayTrainer
from poker.core.models.poker_transformer import PokerTransformer
from poker.core.players.model_player import ModelPlayer
from poker.core.players.random_player import RandomPlayer
from poker.core.ports.checkpoint_store import BaseCheckpointStore
from poker.core.types.rollout import CollectionSeeds
from poker.core.types.training import EpochResult
from poker.infrastructure.game_engine.pokerkit_engine import PokerKitGameEngine


def make_training() -> tuple[SelfPlayTrainer, PpoUpdater]:
    model = PokerTransformer()
    encoder = ObservationEncoder()
    trainer = SelfPlayTrainer(
        learner=ModelPlayer(
            model=model, encoder=encoder, seed=1, policy_version="0"
        ),
        opponents=tuple(RandomPlayer(seed=i) for i in range(5)),
        engine=PokerKitGameEngine(seed=256),
        seat_seed=258,
    )
    return trainer, PpoUpdater(model=model, encoder=encoder)


@pytest.mark.asyncio
async def test_rejects_mismatched_collection_seeds() -> None:
    trainer, updater = make_training()
    store = AsyncMock(spec=BaseCheckpointStore)
    with pytest.raises(ValueError, match="seeds"):
        await learn_epoch_usecase(
            trainer=trainer,
            updater=updater,
            seeds=CollectionSeeds(root=2),
            epoch=0,
            episode_count=1,
            store=store,
        )
    store.save.assert_not_awaited()


@pytest.mark.asyncio
async def test_epoch_returns_collected_update_result() -> None:
    trainer, updater = make_training()
    store = AsyncMock(spec=BaseCheckpointStore)
    expected_output = EpochResult(
        epoch=0,
        policy_version="0",
        episodes=1,
        mean_reward=1.0,
        decisions=1,
        policy_loss=0.1,
        value_loss=0.2,
        entropy=0.3,
    )
    collaborator = AsyncMock(return_value=expected_output)
    with patch(
        "poker.application.learning.learn_usecase._collect_and_update",
        new=collaborator,
    ):
        result = await learn_epoch_usecase(
            trainer=trainer,
            updater=updater,
            seeds=CollectionSeeds(root=1),
            epoch=0,
            episode_count=1,
            store=store,
        )
    assert result is expected_output
    collaborator.assert_awaited_once()
    store.save.assert_awaited_once()


@pytest.mark.asyncio
async def test_resume_returns_loaded_checkpoint() -> None:
    trainer, updater = make_training()
    save_store = AsyncMock(spec=BaseCheckpointStore)
    metrics = EpochResult(
        epoch=0,
        policy_version="0",
        episodes=1,
        mean_reward=1.0,
        decisions=1,
        policy_loss=0.1,
        value_loss=0.2,
        entropy=0.3,
    )
    with patch(
        "poker.application.learning.learn_usecase._collect_and_update",
        new=AsyncMock(return_value=metrics),
    ):
        await learn_epoch_usecase(
            trainer=trainer,
            updater=updater,
            seeds=CollectionSeeds(root=1),
            epoch=0,
            episode_count=1,
            store=save_store,
        )
    expected_output = save_store.save.await_args.kwargs["checkpoint"]
    store = AsyncMock(spec=BaseCheckpointStore)
    store.load = AsyncMock(return_value=expected_output)
    restored_trainer, restored_updater = make_training()
    result = await resume_learning_usecase(
        trainer=restored_trainer,
        updater=restored_updater,
        seeds=CollectionSeeds(root=1),
        store=store,
    )
    assert result is expected_output


@pytest.mark.asyncio
async def test_rejects_incompatible_checkpoint() -> None:
    trainer, updater = make_training()
    save_store = AsyncMock(spec=BaseCheckpointStore)
    metrics = EpochResult(
        epoch=0,
        policy_version="0",
        episodes=1,
        mean_reward=1.0,
        decisions=1,
        policy_loss=0.1,
        value_loss=0.2,
        entropy=0.3,
    )
    with patch(
        "poker.application.learning.learn_usecase._collect_and_update",
        new=AsyncMock(return_value=metrics),
    ):
        await learn_epoch_usecase(
            trainer=trainer,
            updater=updater,
            seeds=CollectionSeeds(root=1),
            epoch=0,
            episode_count=1,
            store=save_store,
        )
    checkpoint = save_store.save.await_args.kwargs["checkpoint"]
    store = AsyncMock(spec=BaseCheckpointStore)
    store.load.return_value = checkpoint
    with pytest.raises(ValueError, match="Incompatible"):
        await resume_learning_usecase(
            trainer=trainer,
            updater=updater,
            seeds=CollectionSeeds(root=2),
            store=store,
        )
