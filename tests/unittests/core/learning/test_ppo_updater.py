# Copyright (c) 2026 YourIndependence. All rights reserved.

from decimal import Decimal

import pytest
import torch

from poker.core.encoding.observation_encoder import ObservationEncoder
from poker.core.learning.ppo_updater import PpoUpdater
from poker.core.models.poker_transformer import PokerTransformer
from poker.core.types.actions import Action
from poker.core.types.actions import ActionKind
from poker.core.types.decisions import PlayerDecision
from poker.core.types.decisions import PolicyTrace
from poker.core.types.rollout import HandTrajectory
from poker.core.types.rollout import RolloutDecision
from poker.core.types.rollout import RolloutEpisode
from tests.mockups.models import make_request


def make_episode(*, version: str = "v1", trace: bool = True) -> RolloutEpisode:
    request = make_request(legal_kinds=(ActionKind.FOLD, ActionKind.CALL))
    action = Action(kind=ActionKind.FOLD)
    policy = (
        PolicyTrace(
            action_index=0,
            log_probability=-0.7,
            policy_version=version,
            state_value=0.0,
        )
        if trace
        else None
    )
    decision = RolloutDecision(
        request=request,
        decision=PlayerDecision(action=action, policy_trace=policy),
        applied_action=action,
        action_mask=(True, False, True) + (False,) * 12,
    )
    return RolloutEpisode(
        index=0,
        seat_seed=1,
        engine_seed=2,
        learner_seat=0,
        trajectory=HandTrajectory(
            hand_id=request.hand_id,
            player_id=request.player_id,
            decisions=(decision,),
            terminal_reward=Decimal("1"),
        ),
    )


def test_ppo_updates_model() -> None:
    model = PokerTransformer()
    updater = PpoUpdater(model=model, encoder=ObservationEncoder())
    before = model.action_head.weight.detach().clone()
    metrics = updater.update(episodes=(make_episode(),), policy_version="v1")
    assert metrics.decisions == 1
    assert not torch.equal(before, model.action_head.weight)


def test_ppo_runs_multiple_optimization_steps() -> None:
    model = PokerTransformer()
    updater = PpoUpdater(
        model=model, encoder=ObservationEncoder(), update_epochs=3
    )
    updater.update(episodes=(make_episode(),), policy_version="v1")
    assert (
        updater.optimizer.state[model.action_head.weight]["step"].item() == 3
    )


@pytest.mark.parametrize(
    "episode", [make_episode(version="old"), make_episode(trace=False)]
)
def test_rejects_unusable_trajectories(episode: RolloutEpisode) -> None:
    updater = PpoUpdater(
        model=PokerTransformer(), encoder=ObservationEncoder()
    )
    with pytest.raises(ValueError):
        updater.update(episodes=(episode,), policy_version="v1")


def test_ppo_updates_in_minibatches() -> None:
    model = PokerTransformer()
    updater = PpoUpdater(
        model=model,
        encoder=ObservationEncoder(),
        update_epochs=2,
        batch_size=2,
    )
    metrics = updater.update(
        episodes=tuple(make_episode() for _ in range(5)), policy_version="v1"
    )
    assert metrics.decisions == 5
    assert (
        updater.optimizer.state[model.action_head.weight]["step"].item() == 6
    )


def test_minibatch_splits_decisions_within_one_hand() -> None:
    episode = make_episode()
    trajectory = episode.trajectory.model_copy(
        update={"decisions": episode.trajectory.decisions * 5}
    )
    episode = episode.model_copy(update={"trajectory": trajectory})
    model = PokerTransformer()
    updater = PpoUpdater(
        model=model,
        encoder=ObservationEncoder(),
        update_epochs=1,
        batch_size=2,
    )
    metrics = updater.update(episodes=(episode,), policy_version="v1")
    assert metrics.decisions == 5
    assert (
        updater.optimizer.state[model.action_head.weight]["step"].item() == 3
    )
