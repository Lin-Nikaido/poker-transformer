# Copyright (c) 2026 YourIndependence. All rights reserved.

"""Train and resume at completed epoch boundaries."""

import copy
import random
from dataclasses import asdict
from typing import cast

import torch

from poker.core.learning.ppo_updater import PPOUpdater
from poker.core.learning.self_play_trainer import CollectionState
from poker.core.learning.self_play_trainer import SelfPlayTrainer
from poker.core.players.model_player import ModelPlayer
from poker.core.players.random_player import RandomPlayer
from poker.core.ports.checkpoint_store import BaseCheckpointStore
from poker.core.types.rollout import CollectionSeeds
from poker.core.types.training import EpochResult


def _learner(
    *,
    trainer: SelfPlayTrainer,
    updater: PPOUpdater,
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
    updater: PPOUpdater,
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
    updater: PPOUpdater,
    seeds: CollectionSeeds,
    epoch: int,
    episode_count: int,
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
    history: list[object] = []
    if epoch:
        previous = await store.load()
        if (
            previous.get("epoch") != epoch
            or previous.get("root_seed") != seeds.root
            or not isinstance(previous.get("history"), list)
            or previous.get("ppo_config")
            != (
                updater.learning_rate,
                updater.clip,
                updater.value_coefficient,
                updater.entropy_coefficient,
                updater.update_epochs,
            )
        ):
            raise ValueError("Checkpoint history does not match current epoch")
        history = cast(list[object], previous["history"])
    result = await _collect_and_update(
        trainer=trainer,
        updater=updater,
        epoch=epoch,
        episode_count=episode_count,
    )
    learner.policy_version = str(epoch + 1)
    _set_frozen_opponents(
        trainer=trainer, updater=updater, seeds=seeds, epoch=epoch + 1
    )
    opponent = trainer.opponents[0]
    if not isinstance(opponent, ModelPlayer):
        raise ValueError("Expected frozen model opponent")
    checkpoint: dict[str, object] = {
        "format_version": 1,
        "epoch": epoch + 1,
        "root_seed": seeds.root,
        "model": dict(updater.model.state_dict()),
        "opponent_model": dict(opponent.model.state_dict()),
        "opponent_version": opponent.policy_version,
        "optimizer": updater.optimizer.state_dict(),
        "ppo_config": (
            updater.learning_rate,
            updater.clip,
            updater.value_coefficient,
            updater.entropy_coefficient,
            updater.update_epochs,
        ),
        "collection": asdict(trainer.snapshot()),
        "torch_rng": torch.get_rng_state(),
        "python_rng": random.getstate(),
        "history": [*history, asdict(result)],
        "episode_count": episode_count,
    }
    await store.save(checkpoint=checkpoint)
    return result


async def _collect_and_update(
    *,
    trainer: SelfPlayTrainer,
    updater: PPOUpdater,
    epoch: int,
    episode_count: int,
) -> EpochResult:
    episodes = await trainer.collect_batch(episode_count=episode_count)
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
    updater: PPOUpdater,
    seeds: CollectionSeeds,
    store: BaseCheckpointStore,
) -> dict[str, object]:
    """Restore and return the checkpoint containing the next epoch number."""
    learner = _learner(trainer=trainer, updater=updater)
    checkpoint = await store.load()
    if (
        checkpoint.get("format_version") != 1
        or checkpoint.get("root_seed") != seeds.root
        or checkpoint.get("ppo_config")
        != (
            updater.learning_rate,
            updater.clip,
            updater.value_coefficient,
            updater.entropy_coefficient,
            updater.update_epochs,
        )
    ):
        raise ValueError("Incompatible training checkpoint")
    epoch = checkpoint.get("epoch")
    collection = checkpoint.get("collection")
    if (
        not isinstance(epoch, int)
        or epoch < 1
        or not isinstance(collection, dict)
        or collection.get("seat_seed") != seeds.training_seat
        or collection.get("engine_seed") != seeds.training_engine
        or checkpoint.get("opponent_version") != str(epoch - 1)
    ):
        raise ValueError("Invalid training checkpoint progress")
    model_state = checkpoint["model"]
    if not isinstance(model_state, dict):
        raise ValueError("Invalid model state")
    updater.model.load_state_dict(model_state)
    optimizer_state = checkpoint["optimizer"]
    if not isinstance(optimizer_state, dict):
        raise ValueError("Invalid optimizer state")
    updater.optimizer.load_state_dict(optimizer_state)
    learner.policy_version = str(epoch)
    _set_frozen_opponents(
        trainer=trainer, updater=updater, seeds=seeds, epoch=epoch
    )
    opponent = trainer.opponents[0]
    if not isinstance(opponent, ModelPlayer) or checkpoint.get(
        "opponent_version"
    ) != str(epoch - 1):
        raise ValueError("Incompatible frozen opponent")
    opponent_state = checkpoint["opponent_model"]
    if not isinstance(opponent_state, dict):
        raise ValueError("Invalid opponent state")
    opponent.model.load_state_dict(opponent_state)
    trainer.restore(state=CollectionState(**collection))
    torch.set_rng_state(cast(torch.Tensor, checkpoint["torch_rng"]))
    python_rng = checkpoint["python_rng"]
    if not isinstance(python_rng, tuple):
        raise ValueError("Invalid Python random state")
    random.setstate(python_rng)
    return checkpoint
