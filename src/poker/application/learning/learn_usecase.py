# Copyright (c) 2026 YourIndependence. All rights reserved.

"""Train and resume at completed epoch boundaries."""

import copy
import random

import torch

from poker.core.learning.ppo_updater import PpoUpdater
from poker.core.learning.self_play_trainer import SelfPlayTrainer
from poker.core.players.model_player import ModelPlayer
from poker.core.players.random_player import RandomPlayer
from poker.core.ports.checkpoint_store import BaseCheckpointStore
from poker.core.types.rollout import CollectionSeeds
from poker.core.types.training import EpochResult
from poker.core.types.training import PpoConfig
from poker.core.types.training import TrainingCheckpoint


def _ppo_config(*, updater: PpoUpdater) -> PpoConfig:
    return PpoConfig(
        learning_rate=updater.learning_rate,
        clip=updater.clip,
        value_coefficient=updater.value_coefficient,
        entropy_coefficient=updater.entropy_coefficient,
        update_epochs=updater.update_epochs,
        batch_size=updater.batch_size,
    )


def _learner(
    *,
    trainer: SelfPlayTrainer,
    updater: PpoUpdater,
) -> ModelPlayer:
    learner = trainer.learner
    if (
        not isinstance(learner, ModelPlayer)
        or learner.model is not updater.model
    ):
        raise ValueError("Trainer and updater must share the learner model")
    return learner


def _set_frozen_opponents(
    *,
    trainer: SelfPlayTrainer,
    updater: PpoUpdater,
    seeds: CollectionSeeds,
    epoch: int,
) -> None:
    learner = _learner(trainer=trainer, updater=updater)
    frozen = copy.deepcopy(updater.model).eval()
    frozen.requires_grad_(False)
    trainer.set_opponents(
        opponents=tuple(
            ModelPlayer(
                model=frozen,
                encoder=learner.encoder,
                seed=(seeds.training_player(index=i) + 256 * epoch) % 2**64,
                policy_version=str(epoch - 1),
            )
            for i in range(1, 6)
        )
    )


async def learn_epoch_usecase(
    *,
    trainer: SelfPlayTrainer,
    updater: PpoUpdater,
    seeds: CollectionSeeds,
    epoch: int,
    rollout_size: int,
    store: BaseCheckpointStore,
) -> EpochResult:
    """Collect one epoch, update, freeze opponents, and save progress."""
    learner = _learner(trainer=trainer, updater=updater)
    if epoch < 0 or learner.policy_version != str(epoch):
        raise ValueError("Epoch and learner policy version disagree")
    state = trainer.snapshot()
    if (
        state.seat_seed != seeds.training_seat
        or state.engine_seed != seeds.training_engine
    ):
        raise ValueError("Collection seeds do not match training seeds")
    if epoch == 0:
        if not all(
            isinstance(player, RandomPlayer) for player in trainer.opponents
        ):
            raise ValueError("The initial opponents must use random policies")
    else:
        for player in trainer.opponents:
            if (
                not isinstance(player, ModelPlayer)
                or player.model is learner.model
                or player.policy_version != str(epoch - 1)
                or any(
                    parameter.requires_grad
                    for parameter in player.model.parameters()
                )
            ):
                raise ValueError(
                    "Opponents must use the previous frozen policy"
                )
    history: tuple[EpochResult, ...] = ()
    if epoch:
        previous = await store.load()
        if (
            previous.epoch != epoch
            or previous.root_seed != seeds.root
            or previous.ppo_config != _ppo_config(updater=updater)
        ):
            raise ValueError("Checkpoint history does not match current epoch")
        history = previous.history
    result = await _collect_and_update(
        trainer=trainer,
        updater=updater,
        epoch=epoch,
        rollout_size=rollout_size,
    )
    learner.policy_version = str(epoch + 1)
    _set_frozen_opponents(
        trainer=trainer, updater=updater, seeds=seeds, epoch=epoch + 1
    )
    opponent = trainer.opponents[0]
    if not isinstance(opponent, ModelPlayer):
        raise ValueError("Expected frozen model opponent")
    checkpoint = TrainingCheckpoint(
        epoch=epoch + 1,
        root_seed=seeds.root,
        model=dict(updater.model.state_dict()),
        opponent_model=dict(opponent.model.state_dict()),
        opponent_version=opponent.policy_version,
        optimizer=updater.optimizer.state_dict(),
        ppo_config=_ppo_config(updater=updater),
        collection=trainer.snapshot(),
        torch_rng=torch.get_rng_state(),
        python_rng=random.getstate(),
        history=(*history, result),
        rollout_size=rollout_size,
    )
    await store.save(checkpoint=checkpoint)
    return result


async def _collect_and_update(
    *,
    trainer: SelfPlayTrainer,
    updater: PpoUpdater,
    epoch: int,
    rollout_size: int,
) -> EpochResult:
    episodes = await trainer.collect_batch(rollout_size=rollout_size)
    metrics = updater.update(episodes=episodes, policy_version=str(epoch))
    return EpochResult(
        epoch=epoch,
        policy_version=str(epoch),
        episodes=len(episodes),
        mean_reward=sum(
            float(item.trajectory.terminal_reward) for item in episodes
        )
        / len(episodes),
        decisions=metrics.decisions,
        policy_loss=metrics.policy_loss,
        value_loss=metrics.value_loss,
        entropy=metrics.entropy,
    )


async def resume_learning_usecase(
    *,
    trainer: SelfPlayTrainer,
    updater: PpoUpdater,
    seeds: CollectionSeeds,
    store: BaseCheckpointStore,
) -> TrainingCheckpoint:
    """Restore and return the checkpoint containing the next epoch number."""
    learner = _learner(trainer=trainer, updater=updater)
    checkpoint = await store.load()
    if (
        checkpoint.root_seed != seeds.root
        or checkpoint.ppo_config != _ppo_config(updater=updater)
    ):
        raise ValueError("Incompatible training checkpoint")
    epoch = checkpoint.epoch
    collection = checkpoint.collection
    if (
        collection.seat_seed != seeds.training_seat
        or collection.engine_seed != seeds.training_engine
        or checkpoint.opponent_version != str(epoch - 1)
    ):
        raise ValueError("Invalid training checkpoint progress")
    updater.model.load_state_dict(checkpoint.model)
    updater.optimizer.load_state_dict(checkpoint.optimizer)
    learner.policy_version = str(epoch)
    _set_frozen_opponents(
        trainer=trainer, updater=updater, seeds=seeds, epoch=epoch
    )
    opponent = trainer.opponents[0]
    if not isinstance(opponent, ModelPlayer):
        raise ValueError("Incompatible frozen opponent")
    opponent.model.load_state_dict(checkpoint.opponent_model)
    trainer.restore(state=collection)
    torch.set_rng_state(checkpoint.torch_rng)
    random.setstate(checkpoint.python_rng)
    return checkpoint
