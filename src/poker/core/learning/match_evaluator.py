# Copyright (c) 2026 YourIndependence. All rights reserved.

"""Evaluate one player in independent six-handed games."""

from decimal import Decimal
from math import sqrt
from random import Random
from statistics import fmean
from statistics import stdev

from poker.core.game_engine.base_game_engine import BaseGameEngine
from poker.core.game_runner.game_runner import GameRunner
from poker.core.players.base_player import BasePlayer
from poker.core.types.match import MatchResult


class MatchEvaluator:
    """
    Own the evaluation roster, seating schedule and game stream.

    Run separately from training when the engine consumes global random state.
    """

    def __init__(
        self,
        *,
        learner: BasePlayer,
        opponents: tuple[BasePlayer, ...],
        engine: BaseGameEngine,
        seat_seed: int,
    ) -> None:
        if (
            len(opponents) != 5
            or len({p.player_id for p in (learner, *opponents)}) != 6
        ):
            raise ValueError("Evaluation requires six distinct players")
        self._learner = learner
        self._opponents = opponents
        self._engine = engine
        self._offset = Random(seat_seed).randrange(6)

    async def evaluate(
        self,
        *,
        hands: int,
    ) -> MatchResult:
        """Play fresh 100 BB hands, rotating every player through each seat."""
        if hands <= 0:
            raise ValueError("Hands must be positive")
        profits: list[float] = []
        counts = [0] * 6
        roster = (self._learner, *self._opponents)
        for index in range(hands):
            game = GameRunner(engine=self._engine)
            for position, player in enumerate(roster):
                seat = (position + index + self._offset) % 6
                game.seat_player(
                    player=player, table_seat=seat, stack=Decimal(100)
                )
            result = await game.run_hand()
            learner_result = next(
                p
                for p in result.players
                if p.player_id == self._learner.player_id
            )
            counts[(index + self._offset) % 6] += 1
            profits.append(float(learner_result.net_profit))
        mean = fmean(profits)
        error = stdev(profits) / sqrt(hands) if hands > 1 else None
        return MatchResult(
            hands=hands,
            total_profit=sum(profits),
            mean_profit=mean,
            standard_error=error,
            confidence_interval_95=(mean - 1.96 * error, mean + 1.96 * error)
            if error is not None
            else None,
            seat_counts=tuple(counts),
        )
