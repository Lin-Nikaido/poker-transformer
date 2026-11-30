# Copyright (c) 2026 YourIndependence. All rights reserved.

from decimal import Decimal

import pytest

from poker.core.environment.poker_environment import PokerEnvironment
from poker.core.types.actions import Action
from poker.core.types.actions import ActionKind
from poker.core.types.primitives import Seat
from tests.mockups.game import MockGameEngine


def test_reset_returns_actor_observation_and_initial_stacks() -> None:
    engine = MockGameEngine()
    environment = PokerEnvironment(game_engine=engine)
    state = environment.reset()
    assert engine.starts == [(Decimal("100"),) * 6]
    assert state.observation.seat is Seat.UTG
    assert state.observation.public_state.current_actor is Seat.UTG
    assert state.legal_actions.action_kinds == (ActionKind.FOLD,)


def test_step_returns_rewards_only_when_hand_ends() -> None:
    environment = PokerEnvironment(game_engine=MockGameEngine())
    environment.reset()
    first = environment.step(action=Action(kind=ActionKind.FOLD))
    assert first.acting_seat is Seat.UTG
    assert first.rewards is None
    assert first.next_state is not None
    assert first.next_state.observation.seat is Seat.MP
    for _ in range(3):
        environment.step(action=Action(kind=ActionKind.FOLD))
    terminal = environment.step(action=Action(kind=ActionKind.FOLD))
    assert terminal.is_terminal
    assert terminal.next_state is None
    assert terminal.rewards == (Decimal(0),) * 4 + (
        Decimal("-0.5"),
        Decimal("0.5"),
    )
    assert sum(terminal.rewards) == 0
    with pytest.raises(ValueError, match="terminal episode"):
        environment.step(action=Action(kind=ActionKind.FOLD))
    assert environment.reset().observation.seat is Seat.UTG


def test_step_requires_reset() -> None:
    environment = PokerEnvironment(game_engine=MockGameEngine())
    with pytest.raises(ValueError, match="Call reset"):
        environment.step(action=Action(kind=ActionKind.FOLD))
