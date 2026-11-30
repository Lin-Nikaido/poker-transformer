# Copyright (c) 2026 YourIndependence. All rights reserved.

"""One-hand environment suitable for reinforcement-learning agents."""

from decimal import Decimal

from poker.core.environment.rewards import calculate_terminal_rewards
from poker.core.game_engine.base_game_engine import BaseGameEngine
from poker.core.types.actions import Action
from poker.core.types.environment import EnvironmentState
from poker.core.types.environment import EnvironmentTransition
from poker.core.types.hand_result import HandResult


class PokerEnvironment:
    """Drive one six-player hand through an injected game engine."""

    def __init__(
        self,
        *,
        game_engine: BaseGameEngine,
    ) -> None:
        self._game_engine = game_engine
        self._started = False
        self._starting_stacks = (Decimal("100"),) * 6

    def reset(self) -> EnvironmentState:
        """Start a fresh 100 BB hand and expose its first decision."""
        self._game_engine.start_hand(starting_stacks=self._starting_stacks)
        self._started = True
        if self._game_engine.is_terminal:
            raise ValueError("A new hand cannot start in a terminal state")
        return self._get_state()

    def step(
        self,
        *,
        action: Action,
    ) -> EnvironmentTransition:
        """Apply one resolved action and return the next state or rewards."""
        if not self._started:
            raise ValueError("Call reset before stepping the environment")
        if self._game_engine.is_terminal:
            raise ValueError("Cannot step a terminal episode")
        acting_seat = self._game_engine.acting_seat
        if acting_seat is None:
            raise ValueError("A nonterminal hand must have an acting player")
        self._game_engine.submit_action(action=action)
        if self._game_engine.is_terminal:
            rewards = calculate_terminal_rewards(
                hand_result=HandResult(
                    starting_stacks=self._starting_stacks,
                    final_stacks=self._game_engine.get_stacks(),
                    initial_big_blind=Decimal("1"),
                ),
            )
            return EnvironmentTransition(
                acting_seat=acting_seat,
                next_state=None,
                rewards=rewards,
                is_terminal=True,
            )
        return EnvironmentTransition(
            acting_seat=acting_seat,
            next_state=self._get_state(),
            rewards=None,
            is_terminal=False,
        )

    def _get_state(self) -> EnvironmentState:
        seat = self._game_engine.acting_seat
        if seat is None:
            raise ValueError("A terminal hand has no decision state")
        return EnvironmentState(
            observation=self._game_engine.get_observation(seat=seat),
            legal_actions=self._game_engine.get_legal_actions(),
        )
