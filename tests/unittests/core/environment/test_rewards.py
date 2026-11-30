# Copyright (c) 2026 YourIndependence. All rights reserved.

from decimal import Decimal

import pytest

from poker.core.environment.rewards import calculate_terminal_rewards
from tests.mockups.game import MockGameEngine
from tests.mockups.game import make_game
from tests.mockups.ids import mock_uuid
from tests.mockups.play import Recorder


@pytest.mark.asyncio
async def test_rewards_use_player_identity_and_big_blind() -> None:
    game = make_game(engine=MockGameEngine())
    observer = Recorder()
    result = await game.run_hand(observer=observer)

    rewards = calculate_terminal_rewards(
        hand_result=result, initial_big_blind=Decimal("0.5")
    )
    assert rewards == {
        **{mock_uuid(index): Decimal("0") for index in range(4)},
        mock_uuid(4): Decimal("-1"),
        mock_uuid(5): Decimal("1"),
    }
    assert sum(rewards.values()) == 0
    assert observer.results == [result]
    assert [request.player_id for request, _ in observer.decisions] == [
        mock_uuid(index) for index in range(5)
    ]


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "blind", [Decimal("0"), Decimal("-1"), Decimal("NaN"), Decimal("Infinity")]
)
async def test_rewards_reject_invalid_big_blind(blind: Decimal) -> None:
    result = await make_game(engine=MockGameEngine()).run_hand()
    with pytest.raises(ValueError, match="finite and positive"):
        calculate_terminal_rewards(hand_result=result, initial_big_blind=blind)
