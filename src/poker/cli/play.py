# Copyright (c) 2026 YourIndependence. All rights reserved.
#
# This software is the confidential and proprietary information of
# YourIndependence. Unauthorized copying, distribution,
# modification, or use outside the organization is strictly prohibited.
#
# For internal use only.
# developer team.
"""Play a hand against random players."""

import asyncio

import typer

from poker.application.play.play_usecase import play_usecase
from poker.core.actions.action_source import BaseActionSource
from poker.core.game_runner.game_runner import GameRunner
from poker.core.players.human_player import HumanPlayer
from poker.core.players.random_player import RandomPlayer
from poker.core.ports.game_observer import BaseGameObserver
from poker.core.types.actions import Action
from poker.core.types.actions import ActionKind
from poker.core.types.actions import BetSize
from poker.core.types.decisions import DecisionRequest
from poker.core.types.decisions import PlayerDecision
from poker.infrastructure.game_engine.pokerkit_engine import PokerKitGameEngine


app = typer.Typer(invoke_without_command=True)


class ConsoleActionSource(BaseActionSource):
    """Read the human player's decision from the terminal."""

    async def read_action(
        self,
        *,
        request: DecisionRequest,
    ) -> Action:
        """Prompt until a legal action is supplied."""
        observation = request.observation
        state = observation.public_state
        cards = ", ".join(
            f"{card.rank.value} of {card.suit.value}"
            for card in observation.private_hand.cards
        )
        board = (
            ", ".join(
                f"{card.rank.value} of {card.suit.value}"
                for card in state.community_cards
            )
            or "none"
        )
        stacks = ", ".join(
            f"{player.seat.value}: {player.stack}" for player in state.players
        )
        legal = ", ".join(
            kind.value for kind in request.legal_actions.action_kinds
        )
        await asyncio.to_thread(
            print,
            f"\nYour cards: {cards}\nStreet: {state.street.value} | Board: {board} | Pot: {state.pot}\nStacks: {stacks}\nActions: {legal} (f=fold, x=check, c=call, b=bet, r=raise)",
        )
        while True:
            raw = (
                (await asyncio.to_thread(input, "Action (e.g. r 0.5): "))
                .strip()
                .lower()
                .split()
            )
            try:
                kind = ActionKind(raw[0])
                if kind not in request.legal_actions.action_kinds:
                    raise ValueError("Action is not legal")
                if kind in (ActionKind.BET, ActionKind.RAISE):
                    if len(raw) != 2:
                        raise ValueError("Provide a pot fraction")
                    return Action(kind=kind, bet_size=BetSize(raw[1]))
                if len(raw) != 1:
                    raise ValueError("Unexpected amount")
                return Action(kind=kind)
            except (ValueError, IndexError):
                await asyncio.to_thread(
                    print,
                    "Invalid action. Bet sizes: 0.2, 0.5, 0.8, 1.0, 1.5, 2.0.",
                )


class ConsoleObserver(BaseGameObserver):
    """Display public decisions without exposing private observations."""

    async def on_decision(
        self,
        *,
        request: DecisionRequest,
        decision: PlayerDecision,
        applied_action: Action,
    ) -> None:
        """Print the applied public action."""
        del decision
        amount = (
            f" to {applied_action.amount}"
            if applied_action.amount is not None
            else ""
        )
        await asyncio.to_thread(
            print,
            f"{request.observation.seat.value}: {applied_action.kind.value}{amount}",
        )


async def _play() -> None:
    game = GameRunner(engine=PokerKitGameEngine())
    game.seat_player(
        player=HumanPlayer(action_source=ConsoleActionSource()), table_seat=0
    )
    for seat in range(1, 6):
        game.seat_player(player=RandomPlayer(), table_seat=seat)
    result = await play_usecase(game_runner=game, observer=ConsoleObserver())
    await asyncio.to_thread(print, "\nHand result")
    for player in result.players:
        await asyncio.to_thread(
            print,
            f"{player.seat.value}: {player.final_stack} ({player.net_profit:+})",
        )


@app.callback()
def play() -> None:
    """Play one hand against five random players."""
    asyncio.run(_play())
