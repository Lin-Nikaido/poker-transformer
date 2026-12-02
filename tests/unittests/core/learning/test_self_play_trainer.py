# Copyright (c) 2026 YourIndependence. All rights reserved.
#
# This software is the confidential and proprietary information of
# YourIndependence. Unauthorized copying, distribution,
# modification, or use outside the organization is strictly prohibited.
#
# For internal use only.
# developer team.
from decimal import Decimal

import pytest
import torch

from poker.core.encoding.observation_encoder import ObservationEncoder
from poker.core.game_runner.game_runner import GameRunner
from poker.core.learning.self_play_trainer import SelfPlayTrainer
from poker.core.models.poker_transformer import PokerTransformer
from poker.core.players.model_player import ModelPlayer
from poker.core.players.random_player import RandomPlayer
from poker.core.types.rollout import CollectionSeeds
from poker.infrastructure.game_engine.pokerkit_engine import PokerKitGameEngine


@pytest.mark.asyncio
async def test_restored_stream_replays_next_hand() -> None:
    def make() -> SelfPlayTrainer:
        torch.manual_seed(17)
        return SelfPlayTrainer(
            learner=ModelPlayer(
                model=PokerTransformer(), encoder=ObservationEncoder(), seed=1
            ),
            opponents=tuple(RandomPlayer(seed=i) for i in range(5)),
            engine=PokerKitGameEngine(seed=2),
            seat_seed=3,
        )

    trainer = make()
    await trainer.collect_batch(episode_count=1)
    state = trainer.snapshot()
    expected = await trainer.collect_batch(episode_count=1)
    restored = make()
    restored.restore(state=state)
    actual = await restored.collect_batch(episode_count=1)
    assert actual[0].learner_seat == expected[0].learner_seat
    assert (
        actual[0].trajectory.terminal_reward
        == expected[0].trajectory.terminal_reward
    )
    assert [d.decision.action for d in actual[0].trajectory.decisions] == [
        d.decision.action for d in expected[0].trajectory.decisions
    ]


@pytest.mark.asyncio
async def test_collects_fresh_ordered_episodes() -> None:
    trainer = SelfPlayTrainer(
        learner=RandomPlayer(seed=10),
        opponents=tuple(RandomPlayer(seed=i) for i in range(5)),
        engine=PokerKitGameEngine(seed=60),
        seat_seed=30,
    )
    first = await trainer.collect_batch(episode_count=2)
    second = await trainer.collect_batch(episode_count=1)
    assert [episode.index for episode in (*first, *second)] == [0, 1, 2]
    assert (
        len({episode.trajectory.hand_id for episode in (*first, *second)}) == 3
    )
    assert all(episode.trajectory.terminated for episode in (*first, *second))
    assert all(
        episode.trajectory.terminal_reward.is_finite() for episode in first
    )
    for episode in first:
        for decision in episode.trajectory.decisions:
            assert (
                decision.request.observation.public_state.hand_complete
                is False
            )
            assert decision.action_mask
        assert episode.trajectory.terminal_reward >= Decimal("-100")


def test_rejects_invalid_roster() -> None:
    learner = RandomPlayer(seed=1)
    opponents = tuple(RandomPlayer(seed=i) for i in range(5))
    with pytest.raises(ValueError, match="five opponents"):
        SelfPlayTrainer(
            learner=learner,
            opponents=opponents[:4],
            engine=PokerKitGameEngine(seed=2),
            seat_seed=3,
        )


@pytest.mark.asyncio
async def test_reproducible_streams_are_independent() -> None:
    def make_trainer() -> SelfPlayTrainer:
        seeds = CollectionSeeds(root=30)
        return SelfPlayTrainer(
            learner=RandomPlayer(seed=seeds.training_player(index=0)),
            opponents=tuple(
                RandomPlayer(seed=seeds.training_player(index=i))
                for i in range(1, 6)
            ),
            engine=PokerKitGameEngine(seed=seeds.training_engine),
            seat_seed=seeds.training_seat,
        )

    first, second = make_trainer(), make_trainer()
    evaluation = GameRunner(
        engine=PokerKitGameEngine(
            seed=CollectionSeeds(root=30).evaluation_engine
        )
    )
    for seat in range(6):
        evaluation.seat_player(
            player=RandomPlayer(
                seed=CollectionSeeds(root=30).evaluation_player(index=seat)
            ),
            table_seat=seat,
        )
    initial = await first.collect_batch(episode_count=3)
    await evaluation.run_hand()
    replay = await second.collect_batch(episode_count=3)
    for a, b in zip(initial, replay, strict=True):
        assert a.learner_seat == b.learner_seat
        assert a.trajectory.terminal_reward == b.trajectory.terminal_reward
        assert [d.request.observation for d in a.trajectory.decisions] == [
            d.request.observation for d in b.trajectory.decisions
        ]
        assert [d.decision for d in a.trajectory.decisions] == [
            d.decision for d in b.trajectory.decisions
        ]


def test_training_and_evaluation_engine_seeds_are_disjoint() -> None:
    seeds = CollectionSeeds(root=30)
    values = {
        seeds.training_engine,
        seeds.evaluation_engine,
        seeds.training_seat,
        seeds.evaluation_seat,
        *(seeds.training_player(index=i) for i in range(6)),
        *(seeds.evaluation_player(index=i) for i in range(6)),
    }
    assert len(values) == 16
    assert max(values) < min(
        CollectionSeeds(root=31).training_engine,
        CollectionSeeds(root=31).evaluation_engine,
    )
    with pytest.raises(ValueError):
        CollectionSeeds(root=-1)
    with pytest.raises(ValueError):
        CollectionSeeds(root=2**56)
    with pytest.raises(ValueError):
        seeds.training_player(index=6)


@pytest.mark.asyncio
async def test_independent_seeds_do_not_require_engine_seed_match() -> None:
    trainer = SelfPlayTrainer(
        learner=RandomPlayer(seed=0),
        opponents=tuple(RandomPlayer(seed=i) for i in range(1, 6)),
        engine=PokerKitGameEngine(seed=999),
        seat_seed=42,
    )
    (episode,) = await trainer.collect_batch(episode_count=1)
    assert episode.seat_seed == 42
    assert episode.engine_seed == 999
