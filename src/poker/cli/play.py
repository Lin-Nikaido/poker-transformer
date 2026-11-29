# Copyright (c) 2026 YourIndependence. All rights reserved.
#
# This software is the confidential and proprietary information of
# YourIndependence. Unauthorized copying, distribution,
# modification, or use outside the organization is strictly prohibited.
#
# For internal use only.
# developer team.
"""Play a session against random players."""

import asyncio
from decimal import Decimal
from decimal import InvalidOperation

import typer

from poker.application.play.play_usecase import play_usecase
from poker.core.actions.action_source import BaseActionSource
from poker.core.game_runner.game_runner import GameRunner
from poker.core.players.human_player import HumanPlayer
from poker.core.players.random_player import RandomPlayer
from poker.core.types.actions import Action
from poker.core.types.actions import ActionKind
from poker.core.types.actions import BetSize
from poker.core.types.cards import Card
from poker.core.types.decisions import DecisionRequest
from poker.core.types.game import HandResult
from poker.core.types.primitives import Seat
from poker.core.types.primitives import Street
from poker.core.types.table import TableState
from poker.infrastructure.game_engine.pokerkit_engine import PokerKitGameEngine


app = typer.Typer(invoke_without_command=True)


class QuitGameError(Exception):
    """End the interactive session."""


def _cards(*, cards: tuple[Card, ...]) -> str:
    return (
        "["
        + ", ".join(f"{card.rank.value}{card.suit.value[0]}" for card in cards)
        + "]"
    )


def _board(*, cards: tuple[Card, ...]) -> str:
    if not cards:
        return "[]"
    groups = (cards[:3], cards[3:4], cards[4:5])
    return " ".join(_cards(cards=group) for group in groups if group)


def _history(
    *,
    state: TableState,
    human_seat: Seat,
) -> str:
    lines = []
    for street in Street:
        entries = getattr(state.action_history, street.value)
        if street is not Street.PREFLOP and not entries:
            continue
        lines.append(f"=== {street.value} ===")
        if street is Street.PREFLOP:
            lines.extend(
                f"{blind.seat.value}: {blind.amount}" for blind in state.blinds
            )
        for entry in entries:
            name = (
                f"{entry.actor.value}(Hiro)"
                if entry.actor == human_seat
                else entry.actor.value
            )
            amount = (
                f" {entry.action.amount}"
                if entry.action.amount is not None
                else ""
            )
            lines.append(f"{name}: {entry.action.kind.value}{amount}")
    return "\n".join(lines)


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
        cards = _cards(cards=observation.private_hand.cards)
        board = _board(cards=state.community_cards)
        width = max(len(str(player.stack)) for player in state.players)
        stacks = "\n".join(
            f"  {player.seat.value:<3}: {player.stack!s:>{width}}"
            + ("  Hiro" if player.seat == observation.seat else "")
            for player in state.players
        )
        legal = ", ".join(
            kind.value for kind in request.legal_actions.action_kinds
        )
        actor = next(
            player
            for player in state.players
            if player.seat == observation.seat
        )
        to_call = min(
            actor.stack,
            max(player.street_bet for player in state.players)
            - actor.street_bet,
        )
        bounds = request.legal_actions
        if ActionKind.CALL in bounds.action_kinds:
            legal = legal.replace("c", f"c({to_call})")
        if bounds.minimum_bet_or_raise_to is not None:
            for kind in (ActionKind.BET, ActionKind.RAISE):
                if kind in bounds.action_kinds:
                    legal = legal.replace(
                        kind.value,
                        f"{kind.value}({bounds.minimum_bet_or_raise_to} to {bounds.maximum_bet_or_raise_to})",
                    )
        await asyncio.to_thread(
            print,
            f"\nStreet: {state.street.value}\nPlayers:\n{stacks}\n\nPot: {state.pot}\nBoard: {board}\n\nActions:\n{_history(state=state, human_seat=observation.seat)}\n{observation.seat.value}(Hiro): ?\n\nYour cards: {cards}\nLegal actions: {legal}",
        )
        while True:
            raw = (
                (
                    await asyncio.to_thread(
                        input, "Action (e.g. r 0.5, q to quit): "
                    )
                )
                .strip()
                .lower()
                .split()
            )
            try:
                if raw == ["q"]:
                    raise QuitGameError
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


async def _show_result(
    *,
    result: HandResult,
    human: HumanPlayer,
) -> None:
    state = result.table_state
    human_seat = next(
        player.seat
        for player in result.players
        if player.player_id == human.player_id
    )
    lines = [
        "\n=== Hand result ===",
        f"Board: {_board(cards=state.community_cards)}",
    ]
    for player in state.players:
        name = (
            f"{player.seat.value}(Hiro)"
            if player.seat == human_seat
            else player.seat.value
        )
        cards = (
            _cards(cards=player.hand.cards)
            if player.hand
            else (
                "[muck]"
                if player.showed is False or player.is_folded
                else "[not shown]"
            )
        )
        winnings = f" Win pot ({player.payout})" if player.payout else ""
        lines.append(
            f"{'*' if player.payout else ' '} {name}: {cards}{winnings}"
        )
    lines.append(
        f"\nHand history\n{_history(state=state, human_seat=human_seat)}"
    )
    await asyncio.to_thread(print, "\n".join(lines))


async def _read_buy_in() -> Decimal | None:
    while True:
        answer = (
            (
                await asyncio.to_thread(
                    input, "Buy-in? [n / amount] (default: quit): "
                )
            )
            .strip()
            .lower()
        )
        if answer in ("", "n", "q"):
            return None
        try:
            amount = Decimal(answer)
            if amount.is_finite() and amount > 0:
                return amount
        except InvalidOperation:
            pass
        await asyncio.to_thread(print, "Enter a positive amount or n to quit.")


async def _play() -> None:
    game = GameRunner(engine=PokerKitGameEngine())
    human = HumanPlayer(action_source=ConsoleActionSource())
    game.seat_player(player=human, table_seat=0)
    for seat in range(1, 6):
        game.seat_player(player=RandomPlayer(), table_seat=seat)
    while True:
        result = await play_usecase(game_runner=game)
        await _show_result(result=result, human=human)
        for player in result.players:
            if player.final_stack != 0:
                continue
            name = (
                f"{player.seat.value}(Hiro)"
                if player.player_id == human.player_id
                else player.seat.value
            )
            await asyncio.to_thread(print, f"{name} has no chips.")
            amount = await _read_buy_in()
            if amount is None:
                return
            game.buy_in(player_id=player.player_id, amount=amount)


@app.callback()
def play() -> None:
    """Play against five random players."""
    try:
        asyncio.run(_play())
    except (KeyboardInterrupt, QuitGameError, EOFError):
        typer.echo("\nSession ended.")
