# Copyright (c) 2026 YourIndependence. All rights reserved.
#
# This software is the confidential and proprietary information of
# YourIndependence. Unauthorized copying, distribution,
# modification, or use outside the organization is strictly prohibited.
#
# For internal use only.
# developer team.
from decimal import Decimal

from poker.core.types.primitives import Seat
from poker.infrastructure.game_engine.pokerkit_engine import PokerKitGameEngine


def test_seed_reproduces_private_cards_across_engines() -> None:
    first = PokerKitGameEngine(seed=42)
    second = PokerKitGameEngine(seed=42)
    for engine in (first, second):
        engine.start_hand(starting_stacks=(Decimal("100"),) * 6)
    assert [
        first.get_observation(seat=seat).private_hand for seat in Seat
    ] == [second.get_observation(seat=seat).private_hand for seat in Seat]
