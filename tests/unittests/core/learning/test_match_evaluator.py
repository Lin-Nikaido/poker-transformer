# Copyright (c) 2026 YourIndependence. All rights reserved.

import pytest

from poker.core.learning.match_evaluator import MatchEvaluator
from poker.core.players.random_player import RandomPlayer
from poker.core.types.match import MatchResult
from poker.infrastructure.game_engine.pokerkit_engine import PokerKitGameEngine


@pytest.mark.asyncio
async def test_evaluation_rotates_seats_and_is_reproducible() -> None:
    async def run() -> MatchResult:
        return await MatchEvaluator(
            learner=RandomPlayer(seed=1),
            opponents=tuple(RandomPlayer(seed=i) for i in range(2, 7)),
            engine=PokerKitGameEngine(seed=7),
            seat_seed=8,
        ).evaluate(hands=12)

    first = await run()
    assert first == await run()
    assert first.hands == 12
    assert first.seat_counts == (2, 2, 2, 2, 2, 2)
    assert first.confidence_interval_95 is not None
    assert first.total_profit == pytest.approx(first.mean_profit * first.hands)
    low, high = first.confidence_interval_95
    assert low <= first.mean_profit <= high


@pytest.mark.asyncio
async def test_single_hand_has_no_estimated_uncertainty() -> None:
    evaluator = MatchEvaluator(
        learner=RandomPlayer(seed=1),
        opponents=tuple(RandomPlayer(seed=i) for i in range(2, 7)),
        engine=PokerKitGameEngine(seed=7),
        seat_seed=8,
    )
    result = await evaluator.evaluate(hands=1)
    assert result.standard_error is None
    assert result.confidence_interval_95 is None


@pytest.mark.asyncio
async def test_evaluation_rejects_empty_matches() -> None:
    evaluator = MatchEvaluator(
        learner=RandomPlayer(seed=1),
        opponents=tuple(RandomPlayer(seed=i) for i in range(2, 7)),
        engine=PokerKitGameEngine(seed=7),
        seat_seed=8,
    )
    with pytest.raises(ValueError):
        await evaluator.evaluate(hands=0)
