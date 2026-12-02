# Copyright (c) 2026 YourIndependence. All rights reserved.
#
# This software is the confidential and proprietary information of
# YourIndependence. Unauthorized copying, distribution,
# modification, or use outside the organization is strictly prohibited.
#
# For internal use only.
# developer team.
"""Play a session against random or model players."""

import asyncio
import secrets
from decimal import Decimal
from decimal import InvalidOperation
from pathlib import Path
from typing import Literal

import typer
from torch import nn

from poker.application.play.play_usecase import play_usecase
from poker.core.actions.action_source import BaseActionSource
from poker.core.encoding.observation_encoder import ObservationEncoder
from poker.core.game_runner.game_runner import GameRunner
from poker.core.models.poker_transformer import PokerTransformer
from poker.core.players.base_player import BasePlayer
from poker.core.players.human_player import HumanPlayer
from poker.core.players.model_player import ModelPlayer
from poker.core.players.random_player import RandomPlayer
from poker.core.types.actions import Action
from poker.core.types.actions import ActionKind
from poker.core.types.actions import BetSize
from poker.core.types.cards import Card
from poker.core.types.decisions import DecisionRequest
from poker.core.types.exceptions import QuitGameError
from poker.core.types.game import HandResult
from poker.core.types.primitives import Seat
from poker.core.types.primitives import Street
from poker.core.types.table import TableState
from poker.infrastructure.checkpoint.file_checkpoint_store import (
    FileCheckpointStore,
)
from poker.infrastructure.game_engine.pokerkit_engine import PokerKitGameEngine


app = typer.Typer(invoke_without_command=True)


def _cards(*, cards: tuple[Card, ...]) -> str:
    return "[" + ", ".join(str(card) for card in cards) + "]"


def _board(*, cards: tuple[Card, ...]) -> str:
    if not cards:
        return "[]"
    groups = (cards[:3], cards[3:4], cards[4:5])
    return " ".join(_cards(cards=group) for group in groups if group)


def _history(
    *,
    state: TableState,
    human_seat: Seat | None,
) -> str:
    lines = []
    for street in Street:
        entries = getattr(state.action_history, street.value)
        lines.append(f"--- {street.value} ---")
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
        if street is state.street:
            break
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
        options = []
        for kind in request.legal_actions.action_kinds:
            if kind is ActionKind.CALL:
                options.append(f"c({to_call})")
            elif kind in (ActionKind.BET, ActionKind.RAISE):
                sizes = []
                for size in BetSize:
                    target = BasePlayer.preview_bet_amount(
                        action=Action(kind=kind, bet_size=size),
                        request=request,
                    )
                    amount = target - actor.street_bet
                    all_in = " as All-in" if amount >= actor.stack else ""
                    sizes.append(f"x{size.value}: {amount}bb{all_in}")
                options.append(f"{kind.value}({', '.join(sizes)})")
            else:
                options.append(kind.value)
        legal = ", ".join(options)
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
        (
            player.seat
            for player in result.players
            if player.player_id == human.player_id
        ),
        None,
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
        f"\n=== Hand history ===\n{_history(state=state, human_seat=human_seat)}\n\n=== Hand End ==="
    )
    await asyncio.to_thread(print, "\n".join(lines))


async def _read_buy_in() -> Decimal | Literal["o"] | None:
    while True:
        answer = (
            (
                await asyncio.to_thread(
                    input,
                    "Buy-in (s amount), sit-out (o), quit (q) [default: quit]: ",
                )
            )
            .strip()
            .lower()
        )
        if answer in ("", "n", "q"):
            return None
        if answer == "o":
            return "o"
        try:
            parts = answer.split()
            amount = Decimal(
                parts[1] if len(parts) == 2 and parts[0] == "s" else answer
            )
            if amount.is_finite() and amount > 0:
                return amount
        except InvalidOperation:
            pass
        await asyncio.to_thread(
            print, "Enter s and a positive amount, o, or q."
        )


async def _play(*, model: nn.Module | None = None) -> None:
    game = GameRunner(engine=PokerKitGameEngine())
    human = HumanPlayer(action_source=ConsoleActionSource())
    game.seat_player(player=human, table_seat=0)
    for seat in range(1, 6):
        opponent = (
            RandomPlayer()
            if model is None
            else ModelPlayer(
                model=model,
                encoder=ObservationEncoder(),
                seed=secrets.randbits(63),
            )
        )
        game.seat_player(player=opponent, table_seat=seat)
    while True:
        await asyncio.to_thread(print, "\n=== Hand Start ===")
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
            if amount == "o":
                if model is not None:
                    await asyncio.to_thread(
                        print,
                        "Model play requires six players. Session ended.",
                    )
                    return
                game.sit_out(player_id=player.player_id)
                if game.player_count < 2:
                    return
            else:
                game.buy_in(player_id=player.player_id, amount=amount)


async def _play_checkpoint(*, checkpoint: Path) -> None:
    saved = await FileCheckpointStore(path=checkpoint).load()
    model = PokerTransformer()
    model.load_state_dict(saved.model)
    await _play(model=model.eval())


@app.callback()
def play(
    *,
    model: bool = False,
    checkpoint: Path | None = None,
) -> None:
    """Play against random players or an untrained model."""
    if model and checkpoint is not None:
        raise typer.BadParameter("Choose either --model or --checkpoint")
    try:
        if checkpoint is not None:
            asyncio.run(_play_checkpoint(checkpoint=checkpoint))
            return
        opponent_model = PokerTransformer().eval() if model else None
        if model:
            typer.echo("Playing against an untrained model.")
        asyncio.run(_play(model=opponent_model))
    except (KeyboardInterrupt, QuitGameError, EOFError):
        typer.echo("\nSession ended.")
