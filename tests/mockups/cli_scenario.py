# Copyright (c) 2026 YourIndependence. All rights reserved.
#
# This software is the confidential and proprietary information of
# YourIndependence. Unauthorized copying, distribution,
# modification, or use outside the organization is strictly prohibited.
#
# For internal use only.
# developer team.
"""Run a deterministic hand with real CLI input and output."""

import asyncio
import json
import sys

from poker.application.play.play_usecase import play_usecase
from poker.cli.play import ConsoleActionSource
from poker.cli.play import _show_result
from poker.core.game_runner.game_runner import GameRunner
from poker.core.players.human_player import HumanPlayer
from poker.core.types.actions import Action
from poker.core.types.actions import ActionKind
from poker.infrastructure.game_engine.pokerkit_engine import PokerKitGameEngine
from poker.infrastructure.game_observer.in_memory_observer import (
    InMemoryObserver,
)
from tests.mockups.game import MockPlayer


async def main() -> None:
    """Play one hand with scripted opponents and real terminal I/O."""
    game = GameRunner(engine=PokerKitGameEngine())
    human = HumanPlayer(action_source=ConsoleActionSource())
    game.seat_player(player=human, table_seat=0)
    for index in range(1, 6):
        preflop = (
            ActionKind.CHECK
            if index == 5 and "raise" not in sys.argv
            else ActionKind.CALL
        )
        actions = [
            Action(kind=preflop),
            *(Action(kind=ActionKind.CHECK) for _ in range(3)),
        ]
        if "two" in sys.argv:
            actions.extend(
                [
                    Action(kind=ActionKind.CALL),
                    *(Action(kind=ActionKind.CHECK) for _ in range(3)),
                ]
            )
        game.seat_player(player=MockPlayer(actions=actions), table_seat=index)
    observer = InMemoryObserver()
    result = await play_usecase(game_runner=game, observer=observer)
    await _show_result(result=result, human=human)
    results = [result]
    if "two" in sys.argv:
        result = await play_usecase(game_runner=game, observer=observer)
        await _show_result(result=result, human=human)
        results.append(result)
    private_hands = {
        record.request.observation.seat.value: [
            str(card) for card in record.request.observation.private_hand.cards
        ]
        for record in observer.records
        if record.request.player_id != human.player_id
    }
    shown = {
        player.seat.value: player.hand is not None
        for player in result.table_state.players
    }
    await asyncio.to_thread(
        print,
        "PRIVATE_HANDS="
        + json.dumps(
            {
                "hands": private_hands,
                "shown": shown,
                "results": [
                    item.model_dump(mode="json", by_alias=True)
                    for item in results
                ],
            }
        ),
        file=sys.stderr,
    )


if __name__ == "__main__":
    asyncio.run(main())
