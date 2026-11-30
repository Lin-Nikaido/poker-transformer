# Copyright (c) 2026 YourIndependence. All rights reserved.
#
# This software is the confidential and proprietary information of
# YourIndependence. Unauthorized copying, distribution,
# modification, or use outside the organization is strictly prohibited.
#
# For internal use only.
# developer team.
"""Collect independent self-play hands for one learner."""

from decimal import Decimal
from random import Random

from poker.core.game_engine.base_game_engine import BaseGameEngine
from poker.core.game_runner.game_runner import GameRunner
from poker.core.learning.rollout_game_observer import RolloutGameObserver
from poker.core.players.base_player import BasePlayer
from poker.core.types.rollout import CollectionSeeds
from poker.core.types.rollout import RolloutEpisode


class SelfPlayTrainer:
    """Own the training collection stream and its seated players."""

    def __init__(
        self,
        *,
        learner: BasePlayer,
        opponents: tuple[BasePlayer, ...],
        engine: BaseGameEngine,
        seed: int,
    ) -> None:
        if len(opponents) != 5:
            raise ValueError("Self-play requires exactly five opponents")
        if len({player.player_id for player in (learner, *opponents)}) != 6:
            raise ValueError("Players must have distinct identities")
        if engine.seed != CollectionSeeds(root=seed).training_engine:
            raise ValueError("Engine seed must match the training seed")
        self._learner = learner
        self._opponents = opponents
        self._engine = engine
        self._seed = seed
        self._random = Random(seed)
        self._episode_count = 0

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
                    training_seed=self._seed,
                    engine_seed=self._engine.seed,
                    learner_seat=players.index(self._learner),
                    trajectory=observer.trajectories[0],
                )
            )
            self._episode_count += 1
        return tuple(episodes)
