# Copyright (c) 2026 YourIndependence. All rights reserved.
#
# This software is the confidential and proprietary information of
# YourIndependence. Unauthorized copying, distribution,
# modification, or use outside the organization is strictly prohibited.
#
# For internal use only.
# developer team.
"""Collect independent self-play hands for one learner."""

from dataclasses import dataclass
from decimal import Decimal
from random import Random

from torch import Tensor

from poker.core.game_engine.base_game_engine import BaseGameEngine
from poker.core.game_runner.game_runner import GameRunner
from poker.core.learning.rollout_game_observer import RolloutGameObserver
from poker.core.players.base_player import BasePlayer
from poker.core.players.model_player import ModelPlayer
from poker.core.players.random_player import RandomPlayer
from poker.core.types.rollout import RolloutEpisode
from poker.core.types.training import RandomState


@dataclass(frozen=True)
class CollectionState:
    """Random streams and progress at a completed hand boundary."""

    seat_seed: int
    engine_seed: int | None
    episode_count: int
    seat_random: RandomState
    engine_random: RandomState
    player_random: tuple[RandomState | Tensor, ...]


class SelfPlayTrainer:
    """Own the training collection stream and its seated players."""

    def __init__(
        self,
        *,
        learner: BasePlayer,
        opponents: tuple[BasePlayer, ...],
        engine: BaseGameEngine,
        seat_seed: int,
    ) -> None:
        if len(opponents) != 5:
            raise ValueError("Self-play requires exactly five opponents")
        if len({player.player_id for player in (learner, *opponents)}) != 6:
            raise ValueError("Players must have distinct identities")
        self._learner = learner
        self._opponents = opponents
        self._engine = engine
        self._seat_seed = seat_seed
        self._random = Random(seat_seed)
        self._episode_count = 0

    @property
    def learner(self) -> BasePlayer:
        """Return the learner used for collection."""
        return self._learner

    @property
    def opponents(self) -> tuple[BasePlayer, ...]:
        """Return the current opponent roster."""
        return self._opponents

    def set_opponents(
        self,
        *,
        opponents: tuple[BasePlayer, ...],
    ) -> None:
        """Replace opponents between completed collections."""
        if (
            len(opponents) != 5
            or len({p.player_id for p in (self._learner, *opponents)}) != 6
        ):
            raise ValueError("Self-play requires five distinct opponents")
        self._opponents = opponents

    def snapshot(self) -> CollectionState:
        """Capture all collection stream states between hands."""
        players = (self._learner, *self._opponents)
        if not all(isinstance(p, ModelPlayer | RandomPlayer) for p in players):
            raise ValueError("Unsupported player sampler")
        return CollectionState(
            seat_seed=self._seat_seed,
            engine_seed=self._engine.seed,
            episode_count=self._episode_count,
            seat_random=self._random.getstate(),
            engine_random=self._engine.random_state(),
            player_random=tuple(p.random_state() for p in players),
        )

    def restore(
        self,
        *,
        state: CollectionState,
    ) -> None:
        """Restore collection progress into an equivalent roster."""
        players = (self._learner, *self._opponents)
        if (
            state.seat_seed != self._seat_seed
            or state.engine_seed != self._engine.seed
            or len(state.player_random) != len(players)
            or state.episode_count < 0
        ):
            raise ValueError("Incompatible collection state")
        for player, random_state in zip(
            players, state.player_random, strict=True
        ):
            if (
                isinstance(player, ModelPlayer)
                and isinstance(random_state, Tensor)
            ) or (
                isinstance(player, RandomPlayer)
                and isinstance(random_state, tuple)
            ):
                player.restore_random_state(state=random_state)
            else:
                raise ValueError("Incompatible player sampler state")
        self._random.setstate(state.seat_random)
        self._engine.restore_random_state(state=state.engine_random)
        self._episode_count = state.episode_count

    async def collect_batch(
        self,
        *,
        episode_count: int,
    ) -> tuple[RolloutEpisode, ...]:
        """Run fresh 100 BB hands in collection order."""
        if episode_count <= 0:
            raise ValueError("Episode count must be positive")
        episodes: list[RolloutEpisode] = []
        for _ in range(episode_count):
            game = GameRunner(engine=self._engine)
            players = [self._learner, *self._opponents]
            self._random.shuffle(players)
            for seat, player in enumerate(players):
                game.seat_player(
                    player=player, table_seat=seat, stack=Decimal("100")
                )
            observer = RolloutGameObserver(
                learner_id=self._learner.player_id,
                initial_big_blind=Decimal("1"),
            )
            await game.run_hand(observer=observer)
            episodes.append(
                RolloutEpisode(
                    index=self._episode_count,
                    seat_seed=self._seat_seed,
                    engine_seed=self._engine.seed,
                    learner_seat=players.index(self._learner),
                    trajectory=observer.trajectories[0],
                )
            )
            self._episode_count += 1
        return tuple(episodes)
