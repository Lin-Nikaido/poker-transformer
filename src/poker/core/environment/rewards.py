# Copyright (c) 2026 YourIndependence. All rights reserved.

"""Per-hand reward calculation."""

from decimal import Decimal
from uuid import UUID

from poker.core.types.game import HandResult


def calculate_terminal_rewards(
    *,
    hand_result: HandResult,
    initial_big_blind: Decimal,
) -> dict[UUID, Decimal]:
    """Return each player's chip profit normalized by the initial big blind."""
    if not initial_big_blind.is_finite() or initial_big_blind <= 0:
        raise ValueError("The initial big blind must be finite and positive")
    return {
        player.player_id: player.net_profit / initial_big_blind
        for player in hand_result.players
    }
