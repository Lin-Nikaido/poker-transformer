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

from poker.core.types.actions import Action
from poker.core.types.actions import ActionKind
from poker.core.types.decisions import PlayerDecision
from poker.infrastructure.game_observer.in_memory_observer import (
    InMemoryObserver,
)
from tests.mockups.game import MockGameEngine
from tests.mockups.game import make_game
from tests.mockups.models import make_request


@pytest.mark.asyncio
async def test_records_decision_and_applied_action_as_snapshots() -> None:
    observer = InMemoryObserver()
    request = make_request(legal_kinds=(ActionKind.RAISE,))
    decision = PlayerDecision(action=Action(kind=ActionKind.RAISE, amount=3))
    applied = Action(kind=ActionKind.RAISE, amount=3)

    await observer.on_decision(
        request=request, decision=decision, applied_action=applied
    )
    request.observation.public_state.players[0].stack = Decimal("50")
    decision.action.amount = Decimal("4")
    applied.amount = Decimal("5")

    record = observer.records[0]
    assert record.request.observation.public_state.players[0].stack == 100
    assert record.decision.action.amount == 3
    assert record.applied_action.amount == 3


@pytest.mark.asyncio
async def test_records_each_completed_hand() -> None:
    observer = InMemoryObserver()
    game = make_game(engine=MockGameEngine())
    result = await game.run_hand(observer=observer)

    assert len(observer.hand_results) == 1
    assert observer.hand_results[0] == result
    assert observer.hand_results[0].table_state.hand_complete is True
    assert len(observer.records) == 5
