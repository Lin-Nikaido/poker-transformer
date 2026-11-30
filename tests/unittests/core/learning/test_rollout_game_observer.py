# Copyright (c) 2026 YourIndependence. All rights reserved.

from decimal import Decimal

import pytest

from poker.core.learning.rollout_game_observer import RolloutGameObserver
from poker.core.types.actions import Action
from poker.core.types.actions import ActionKind
from poker.core.types.decisions import PlayerDecision
from poker.core.types.decisions import PolicyTrace
from tests.mockups.game import MockGameEngine
from tests.mockups.game import make_game
from tests.mockups.ids import mock_uuid
from tests.mockups.models import make_request


@pytest.mark.parametrize(
    "blind", [Decimal("0"), Decimal("-1"), Decimal("NaN"), Decimal("Infinity")]
)
def test_rejects_invalid_initial_big_blind(blind: Decimal) -> None:
    with pytest.raises(ValueError, match="finite and positive"):
        RolloutGameObserver(learner_id=mock_uuid(4), initial_big_blind=blind)


@pytest.mark.asyncio
async def test_rejects_hand_without_learner() -> None:
    observer = RolloutGameObserver(
        learner_id=mock_uuid(99), initial_big_blind=Decimal("1")
    )
    result = await make_game(engine=MockGameEngine()).run_hand()
    with pytest.raises(ValueError, match="did not participate"):
        await observer.on_hand_end(result=result)
    assert observer.trajectories == ()


@pytest.mark.asyncio
async def test_collects_only_learner_decisions_and_terminal_reward() -> None:
    game = make_game(engine=MockGameEngine())
    observer = RolloutGameObserver(
        learner_id=mock_uuid(4), initial_big_blind=Decimal("0.5")
    )
    result = await game.run_hand(observer=observer)
    trajectory = observer.trajectories[0]
    assert trajectory.hand_id == result.hand_id
    assert trajectory.player_id == mock_uuid(4)
    assert trajectory.terminal_reward == Decimal("-1")
    assert len(trajectory.decisions) == 1
    record = trajectory.decisions[0]
    assert record.request.player_id == mock_uuid(4)
    assert record.request.revision == 4
    assert record.action_mask == (True,) + (False,) * 14
    assert record.decision.action.kind is ActionKind.FOLD
    assert record.applied_action.kind is ActionKind.FOLD
    assert all(
        player.hand is None
        for player in record.request.observation.public_state.players
    )
    with pytest.raises(ValueError, match="already complete"):
        await observer.on_hand_end(result=result)


@pytest.mark.asyncio
async def test_retains_sampling_trace_and_snapshots_in_order() -> None:
    observer = RolloutGameObserver(
        learner_id=mock_uuid(1), initial_big_blind=Decimal("1")
    )
    request = make_request(legal_kinds=(ActionKind.FOLD, ActionKind.CALL))
    action = Action(kind=ActionKind.FOLD)
    decision = PlayerDecision(
        action=action,
        policy_trace=PolicyTrace(
            state_value=2.5,
            action_index=0,
            log_probability=-0.7,
            policy_version="v1",
        ),
    )
    await observer.on_decision(
        request=request, decision=decision, applied_action=action
    )
    request.observation.public_state.players[0].stack = Decimal("25")
    with pytest.raises(ValueError, match="in order"):
        await observer.on_decision(
            request=request, decision=decision, applied_action=action
        )
    second_request = request.model_copy(update={"revision": 3}, deep=True)
    await observer.on_decision(
        request=second_request, decision=decision, applied_action=action
    )

    game = make_game(engine=MockGameEngine())
    result = await game.run_hand()
    result = result.model_copy(update={"hand_id": request.hand_id})
    await observer.on_hand_end(result=result)
    assert [
        item.request.revision for item in observer.trajectories[0].decisions
    ] == [0, 3]
    saved = observer.trajectories[0].decisions[0]
    assert saved.request.observation.public_state.players[0].stack == Decimal(
        "100"
    )
    assert saved.decision.policy_trace == decision.policy_trace
    assert saved.action_mask[:3] == (True, False, True)
    saved.request.observation.public_state.players[0].stack = Decimal("20")
    assert observer.trajectories[0].decisions[
        0
    ].request.observation.public_state.players[0].stack == Decimal("100")


@pytest.mark.asyncio
async def test_learner_without_decisions_still_receives_hand_reward() -> None:
    observer = RolloutGameObserver(
        learner_id=mock_uuid(5), initial_big_blind=Decimal("1")
    )
    result = await make_game(engine=MockGameEngine()).run_hand(
        observer=observer
    )
    assert observer.trajectories[0].decisions == ()
    assert observer.trajectories[0].terminal_reward == Decimal("0.5")
    assert observer.trajectories[0].hand_id == result.hand_id
