# Copyright (c) 2026 YourIndependence. All rights reserved.
#
# This software is the confidential and proprietary information of
# YourIndependence. Unauthorized copying, distribution,
# modification, or use outside the organization is strictly prohibited.
#
# For internal use only.
# developer team.
"""Function-only application entry point for an injected game."""

from poker.core.game_runner.game_runner import GameRunner
from poker.core.ports.game_observer import BaseGameObserver
from poker.core.types.game import HandResult


async def play_usecase(
    *,
    game_runner: GameRunner,
    observer: BaseGameObserver | None = None,
) -> HandResult:
    """Play a hand without retaining application-layer state."""
    return await game_runner.run_hand(observer=observer)
