# Copyright (c) 2026 YourIndependence. All rights reserved.

from decimal import Decimal

from poker.core.environment.poker_environment import PokerEnvironment
from poker.core.types.actions import Action
from poker.core.types.actions import ActionKind
from poker.core.types.primitives import Seat
from poker.infrastructure.game_engine.pokerkit_engine import PokerKitGameEngine


def test_fold_episode_exposes_only_actor_cards_and_zero_sum_rewards() -> None:
    environment = PokerEnvironment(game_engine=PokerKitGameEngine())
    state = environment.reset()
    assert state.observation.seat is Seat.UTG
    assert len(state.observation.private_hand.cards) == 2
    assert all(
        player.hand is None and player.shown_hand is None
        for player in state.observation.public_state.players
    )
    for _ in range(5):
        transition = environment.step(action=Action(kind=ActionKind.FOLD))
    assert transition.is_terminal
    assert transition.rewards == (Decimal(0),) * 4 + (
        Decimal("-0.5"),
        Decimal("0.5"),
    )
    assert environment.reset().observation.seat is Seat.UTG
