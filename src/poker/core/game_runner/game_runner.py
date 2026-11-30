# Copyright (c) 2026 YourIndependence. All rights reserved.
#
# This software is the confidential and proprietary information of
# YourIndependence. Unauthorized copying, distribution,
# modification, or use outside the organization is strictly prohibited.
#
# For internal use only.
# developer team.
"""A six-max game with stable identities and an injected hand engine."""

from decimal import Decimal
from uuid import UUID
from uuid import uuid4

from poker.core.game_engine.base_game_engine import BaseGameEngine
from poker.core.players.base_player import BasePlayer
from poker.core.ports.game_observer import BaseGameObserver
from poker.core.types.actions import Action
from poker.core.types.decisions import DecisionRequest
from poker.core.types.game import HandLayout
from poker.core.types.game import HandResult
from poker.core.types.game import PlayerHandResult
from poker.core.types.primitives import Seat


class GameRunner:
    """Own seating, position rotation, and consecutive hand lifecycles."""

    def __init__(
        self,
        *,
        engine: BaseGameEngine,
    ) -> None:
        self._engine = engine
        self._players: dict[int, BasePlayer] = {}
        self._stacks: dict[UUID, Decimal] = {}
        self._position_players: tuple[BasePlayer, ...] = ()
        self._starting_stacks: tuple[Decimal, ...] = ()
        self._hand_id: UUID | None = None
        self._revision = 0
        self._buy_ins: dict[UUID, Decimal] = {}
        self._position_seats: tuple[Seat, ...] = ()
        self._button: int | None = None
        self._small_blind: int | None = None
        self._big_blind: int | None = None

    def seat_player(
        self,
        *,
        player: BasePlayer,
        table_seat: int,
        stack: Decimal = Decimal("100"),
    ) -> None:
        """Seat a player without starting a hand or assigning private cards."""
        if self._hand_id is not None:
            raise ValueError("Players can only be seated before a hand starts")
        if table_seat not in range(6) or table_seat in self._players:
            raise ValueError(
                "Each player requires a unique table seat from 0 to 5"
            )
        if player.player_id in self._stacks:
            raise ValueError("Each player must have a unique identity")
        if not stack.is_finite() or stack <= 0:
            raise ValueError("Starting stacks must be finite and positive")
        self._players[table_seat] = player
        self._stacks[player.player_id] = stack

    @property
    def is_terminal(self) -> bool:
        """Return whether the current hand has completed."""
        return self._hand_id is not None and self._engine.is_terminal

    def buy_in(
        self,
        *,
        player_id: UUID,
        amount: Decimal,
    ) -> None:
        """Add chips for a seated player between hands."""
        if not self.is_terminal:
            raise ValueError("Buy-ins are only allowed after a hand")
        if player_id not in self._stacks:
            raise ValueError("The player is not seated")
        if not amount.is_finite() or amount <= 0:
            raise ValueError("Buy-in must be finite and positive")
        self._buy_ins[player_id] = (
            self._buy_ins.get(player_id, Decimal(0)) + amount
        )

    def sit_out(
        self,
        *,
        player_id: UUID,
    ) -> None:
        """Remove a player between hands while retaining physical positions."""
        if not self.is_terminal:
            raise ValueError("Players can only leave between hands")
        seat = next(
            (
                seat
                for seat, player in self._players.items()
                if player.player_id == player_id
            ),
            None,
        )
        if seat is None:
            raise ValueError("The player is not seated")
        del self._players[seat]
        self._stacks.pop(player_id)
        self._buy_ins.pop(player_id, None)

    @property
    def player_count(self) -> int:
        """Return the number of players currently seated."""
        return len(self._players)

    def _next_occupied(
        self,
        *,
        after: int,
    ) -> int:
        return next(
            (after + offset) % 6
            for offset in range(1, 7)
            if (after + offset) % 6 in self._players
        )

    def start_hand(self) -> None:
        """Preserve initial positions, then rotate and carry settled stacks."""
        if not 2 <= len(self._players) <= 6:
            raise ValueError("A six-max game requires two to six players")
        if self._hand_id is not None and not self.is_terminal:
            raise ValueError(
                "The current hand must finish before starting another"
            )
        stacks = self._stacks.copy()
        if self._hand_id is not None:
            for player, stack in zip(
                self._position_players,
                self._engine.get_stacks(),
                strict=True,
            ):
                if player.player_id in stacks:
                    stacks[player.player_id] = stack
            for player_id, amount in self._buy_ins.items():
                stacks[player_id] += amount
            if self._big_blind is None or self._small_blind is None:
                raise RuntimeError("Previous blind positions are missing")
            big_blind = self._next_occupied(after=self._big_blind)
            small_blind = self._big_blind
            button = self._small_blind
        else:
            button = 3
            small_blind = self._next_occupied(after=button)
            big_blind = self._next_occupied(after=small_blind)
        if len(self._players) == 2:
            small_blind = self._next_occupied(after=big_blind)
            button = small_blind

        positions: dict[int, Seat] = {big_blind: Seat.BB}
        if small_blind in self._players and small_blind != big_blind:
            positions[small_blind] = Seat.SB
        if button in self._players and button not in positions:
            positions[button] = Seat.BTN
        remaining = [
            (big_blind + offset) % 6
            for offset in range(1, 7)
            if (big_blind + offset) % 6 in self._players
            and (big_blind + offset) % 6 not in positions
        ]
        positions.update(
            zip(remaining, (Seat.UTG, Seat.MP, Seat.CO), strict=False)
        )
        public_seats = tuple(
            seat for seat in Seat if seat in positions.values()
        )
        players = tuple(
            self._players[
                next(index for index, pos in positions.items() if pos == seat)
            ]
            for seat in public_seats
        )
        clockwise = tuple(
            positions[index]
            for offset in range(1, 7)
            if (index := (button + offset) % 6) in positions
        )
        starting_stacks = tuple(stacks[player.player_id] for player in players)
        if any(stack <= 0 for stack in starting_stacks):
            raise ValueError(
                "All seated players need chips before starting a hand"
            )
        hand_id = uuid4()
        layout = HandLayout(
            clockwise_seats=clockwise,
            small_blind=positions.get(small_blind),
        )
        if len(players) == 6:
            self._engine.start_hand(starting_stacks=starting_stacks)
        else:
            self._engine.start_hand(
                starting_stacks=starting_stacks, layout=layout
            )
        self._buy_ins.clear()
        self._stacks = stacks
        self._position_players = players
        self._position_seats = public_seats
        self._button, self._small_blind, self._big_blind = (
            button,
            small_blind,
            big_blind,
        )
        self._starting_stacks = starting_stacks
        self._hand_id = hand_id
        self._revision = 0

    def get_player(
        self,
        *,
        seat: Seat,
    ) -> BasePlayer:
        """Resolve a hand position to its stable player object."""
        if self._hand_id is None:
            raise ValueError("Start a hand before resolving a position")
        return self._position_players[self._position_seats.index(seat)]

    def get_decision_request(self) -> DecisionRequest | None:
        """Return an isolated observation for the next acting player."""
        if self._hand_id is None or self.is_terminal:
            return None
        seat = self._engine.acting_seat
        if seat is None:
            raise RuntimeError("A running hand must have an acting player")
        return DecisionRequest(
            player_id=self.get_player(seat=seat).player_id,
            hand_id=self._hand_id,
            revision=self._revision,
            observation=self._engine.get_observation(seat=seat).model_copy(
                deep=True
            ),
            legal_actions=self._engine.get_legal_actions().model_copy(
                deep=True
            ),
        )

    def submit_action(
        self,
        *,
        request: DecisionRequest,
        action: Action,
    ) -> Action:
        """Reject stale or out-of-turn decisions before touching the engine."""
        seat = self._engine.acting_seat
        if self._hand_id is None or self.is_terminal or seat is None:
            raise ValueError("There is no acting player")
        if (
            request.hand_id != self._hand_id
            or request.revision != self._revision
            or request.player_id != self.get_player(seat=seat).player_id
            or request.observation.seat != seat
        ):
            raise ValueError(
                "The decision request is stale or belongs to another player"
            )
        applied_action = self._engine.submit_action(action=action)
        self._revision += 1
        return applied_action

    def get_hand_result(self) -> HandResult:
        """Attribute terminal chip profit to each player before rotating."""
        if not self.is_terminal or self._hand_id is None:
            raise ValueError("The hand must finish before reading its result")
        return HandResult(
            hand_id=self._hand_id,
            table_state=self._engine.get_table_state(),
            players=tuple(
                PlayerHandResult(
                    player_id=player.player_id,
                    seat=seat,
                    starting_stack=initial,
                    final_stack=final,
                )
                for player, seat, initial, final in zip(
                    self._position_players,
                    self._position_seats,
                    self._starting_stacks,
                    self._engine.get_stacks(),
                    strict=True,
                )
            ),
        )

    async def run_hand(
        self,
        *,
        observer: BaseGameObserver | None = None,
    ) -> HandResult:
        """Start and complete one hand using the seated players' behavior."""
        self.start_hand()
        while not self.is_terminal:
            request = self.get_decision_request()
            if request is None:
                raise RuntimeError(
                    "A running hand must expose a decision request"
                )
            player = self.get_player(seat=request.observation.seat)
            decision = await player.select_action(request=request)
            applied_action = self.submit_action(
                request=request,
                action=decision.action,
            )
            if observer is not None:
                await observer.on_decision(
                    request=request,
                    decision=decision,
                    applied_action=applied_action,
                )
        result = self.get_hand_result()
        if observer is not None:
            await observer.on_hand_end(result=result)
        return result
