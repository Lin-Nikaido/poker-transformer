# Copyright (c) 2026 YourIndependence. All rights reserved.
#
# This software is the confidential and proprietary information of
# YourIndependence. Unauthorized copying, use or distribution is prohibited.

"""Game-engine port consumed by poker use cases."""

from abc import ABC
from abc import abstractmethod
from decimal import Decimal

from poker.core.types.actions import Action
from poker.core.types.game import HandLayout
from poker.core.types.legal_actions import LegalActions
from poker.core.types.primitives import Seat
from poker.core.types.table import PlayerObservation
from poker.core.types.table import TableState
from poker.core.types.training import RandomState


class BaseGameEngine(ABC):
    """Execute one hand independently of seating and player behavior."""

    def __init__(
        self,
        *,
        seed: int | None = None,
    ) -> None:
        """Initialize the engine's seed for independent game randomness."""
        self._seed = seed

    @property
    def seed(self) -> int | None:
        """Return the seed used to initialize this engine."""
        return self._seed

    def random_state(self) -> RandomState:
        """Return the engine sampler state when supported."""
        raise NotImplementedError

    def restore_random_state(
        self,
        *,
        state: RandomState,
    ) -> None:
        """Restore the engine sampler state when supported."""
        raise NotImplementedError

    @abstractmethod
    def get_table_state(self) -> TableState:
        """Return the public table state."""
        ...

    @abstractmethod
    def start_hand(
        self,
        *,
        starting_stacks: tuple[Decimal, ...],
        layout: HandLayout | None = None,
    ) -> None:
        """Start a hand with stacks ordered by the occupied public positions."""
        ...

    @property
    @abstractmethod
    def acting_seat(self) -> Seat | None:
        """Return the seat that must act next, if one exists."""
        ...

    @property
    @abstractmethod
    def is_terminal(self) -> bool:
        """Return whether the hand is complete."""
        ...

    @abstractmethod
    def get_legal_actions(self) -> LegalActions:
        """Return legal decisions for the acting player."""
        ...

    @abstractmethod
    def submit_action(
        self,
        *,
        action: Action,
    ) -> Action:
        """Apply an action with resolved betting targets and return its result."""
        ...

    @abstractmethod
    def get_observation(
        self,
        *,
        seat: Seat,
    ) -> PlayerObservation:
        """Return public state and only the requested player's private hand."""
        ...

    @abstractmethod
    def get_stacks(self) -> tuple[Decimal, ...]:
        """Return current or settled stacks in position order."""
        ...
