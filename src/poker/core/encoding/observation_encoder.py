# Copyright (c) 2026 YourIndependence. All rights reserved.
#
# This software is the confidential and proprietary information of
# YourIndependence. Unauthorized copying, distribution,
# modification, or use outside the organization is strictly prohibited.
#
# For internal use only.
# developer team.
"""Encode player-visible state for both training and inference."""

import torch
from torch import Tensor

from poker.core.ports.observation_encoder import BaseObservationEncoder
from poker.core.types.actions import Action
from poker.core.types.actions import ActionKind
from poker.core.types.cards import Card
from poker.core.types.cards import Suit
from poker.core.types.encoded_observation import EncodedAction
from poker.core.types.encoded_observation import EncodedObservation
from poker.core.types.primitives import Seat
from poker.core.types.primitives import Street
from poker.core.types.table import PlayerObservation


SEQUENCE_LENGTH = 128
FEATURE_COUNT = 243
SEATS = tuple(Seat)
STREETS = tuple(Street)


def _cards(*, cards: tuple[Card, ...]) -> Tensor:
    result = torch.zeros(52)
    for card in cards:
        index = (card.rank.to_num() - 2) * 4 + tuple(Suit).index(card.suit)
        result[index] = 1
    return result


def _one_hot(
    *,
    index: int,
    size: int,
) -> Tensor:
    result = torch.zeros(size)
    result[index] = 1
    return result


class ObservationEncoder(BaseObservationEncoder):
    """Encode six-player public snapshots into a decision sequence."""

    def encode(
        self,
        *,
        observation: PlayerObservation,
    ) -> EncodedObservation:
        """Convert a player-safe snapshot to action vectors and a mask."""
        state = observation.public_state
        street_index = STREETS.index(state.street)
        if len(state.community_cards) > (0, 3, 4, 5)[street_index]:
            raise ValueError("Community cards contain future information")
        if any(
            getattr(state.action_history, street.value)
            for street in STREETS[street_index + 1 :]
        ):
            raise ValueError("Action history contains future information")
        players = {player.seat: player for player in state.players}
        if len(state.players) != 6 or set(players) != set(SEATS):
            raise ValueError(
                "Observation must contain all six unique positions"
            )
        cards = torch.cat(
            (
                _cards(cards=observation.private_hand.cards),
                _cards(cards=state.community_cards[:3]),
                _cards(cards=state.community_cards[3:4]),
                _cards(cards=state.community_cards[4:5]),
            )
        )
        stacks = torch.tensor([float(players[seat].stack) for seat in SEATS])
        folded = torch.tensor(
            [float(players[seat].is_folded) for seat in SEATS]
        )
        all_in = torch.tensor(
            [float(players[seat].is_all_in) for seat in SEATS]
        )
        history = [
            (street, entry)
            for street in STREETS[: street_index + 1]
            for entry in getattr(state.action_history, street.value)
        ][-(SEQUENCE_LENGTH - 1) :]
        matrix = torch.zeros((SEQUENCE_LENGTH, FEATURE_COUNT))
        mask = torch.zeros(SEQUENCE_LENGTH, dtype=torch.bool)
        for index, (street, entry) in enumerate(history):
            matrix[index] = self._encode_action(
                cards=cards,
                position=entry.actor,
                street=street,
                pot=float(state.pot),
                stacks=stacks,
                folded=folded,
                all_in=all_in,
                action=entry.action,
            ).vector
        matrix[len(history)] = self._encode_action(
            cards=cards,
            position=observation.seat,
            street=state.street,
            pot=float(state.pot),
            stacks=stacks,
            folded=folded,
            all_in=all_in,
            action=None,
        ).vector
        mask[: len(history) + 1] = True
        return EncodedObservation(matrix=matrix, mask=mask)

    def _encode_action(
        self,
        *,
        cards: Tensor,
        position: Seat,
        street: Street,
        pot: float,
        stacks: Tensor,
        folded: Tensor,
        all_in: Tensor,
        action: Action | None,
    ) -> EncodedAction:
        action_vector = (
            torch.zeros(5)
            if action is None
            else _one_hot(index=tuple(ActionKind).index(action.kind), size=5)
        )
        amount = (
            0.0
            if action is None or action.amount is None
            else float(action.amount)
        )
        return EncodedAction(
            cards=cards,
            position=_one_hot(index=SEATS.index(position), size=6),
            street=_one_hot(index=STREETS.index(street), size=4),
            pot=torch.tensor([pot]),
            stacks=stacks,
            folded=folded,
            all_in=all_in,
            action=action_vector,
            amount=torch.tensor([amount]),
        )
