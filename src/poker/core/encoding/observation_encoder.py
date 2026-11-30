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

from poker.core.ports.observation_encoder import BaseObservationEncoder
from poker.core.types.actions import ActionKind
from poker.core.types.actions import BetSize
from poker.core.types.cards import Card
from poker.core.types.cards import Suit
from poker.core.types.encoded_observation import EncodedObservation
from poker.core.types.primitives import Seat
from poker.core.types.primitives import Street
from poker.core.types.table import PlayerObservation


HISTORY_LENGTH = 128
SEATS = tuple(Seat)
STREETS = tuple(Street)


def _card_id(card: Card) -> int:
    return (card.rank.to_num() - 2) * 4 + tuple(Suit).index(card.suit) + 1


def _seat_id(seat: Seat | None) -> int:
    return 0 if seat is None else SEATS.index(seat) + 1


class ObservationEncoder(BaseObservationEncoder):
    """Encode public snapshots without accessing engine or opponent state."""

    def encode(
        self,
        *,
        observation: PlayerObservation,
    ) -> EncodedObservation:
        """Convert a player-safe snapshot to fixed-size tensors."""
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
        if (
            len(players) != len(state.players)
            or observation.seat not in players
        ):
            raise ValueError(
                "Player seats must be unique and include the observer"
            )
        stacks = torch.zeros(6)
        seat_mask = torch.zeros(6, dtype=torch.bool)
        amounts = torch.zeros((6, 3))
        flags = torch.zeros((6, 3), dtype=torch.bool)
        shown_cards = torch.zeros((6, 2), dtype=torch.long)
        blinds = torch.zeros(6)
        for seat, player in players.items():
            index = SEATS.index(seat)
            seat_mask[index] = True
            stacks[index] = float(player.stack)
            amounts[index] = torch.tensor(
                [
                    float(player.committed),
                    float(player.street_bet),
                    float(player.payout),
                ]
            )
            flags[index] = torch.tensor(
                [player.is_folded, player.is_all_in, bool(player.showed)]
            )
            if player.showed and player.shown_hand is not None:
                shown_cards[index] = torch.tensor(
                    [_card_id(card) for card in player.shown_hand.cards]
                )
        for blind in state.blinds:
            blinds[SEATS.index(blind.seat)] += float(blind.amount)
        history = [
            (street, entry)
            for street in STREETS[: street_index + 1]
            for entry in getattr(state.action_history, street.value)
        ][-HISTORY_LENGTH:]
        categories = torch.zeros((HISTORY_LENGTH, 4), dtype=torch.long)
        history_amounts = torch.zeros(HISTORY_LENGTH)
        mask = torch.zeros(HISTORY_LENGTH, dtype=torch.bool)
        for index, (street, entry) in enumerate(history):
            action = entry.action
            categories[index] = torch.tensor(
                [
                    STREETS.index(street) + 1,
                    _seat_id(entry.actor),
                    tuple(ActionKind).index(action.kind) + 1,
                    0
                    if action.bet_size is None
                    else tuple(BetSize).index(action.bet_size) + 1,
                ]
            )
            if action.amount is not None:
                history_amounts[index] = float(action.amount)
            mask[index] = True
        cards = [_card_id(card) for card in state.community_cards]
        return EncodedObservation(
            private_cards=torch.tensor(
                [_card_id(card) for card in observation.private_hand.cards]
            ),
            community_cards=torch.tensor(cards + [0] * (5 - len(cards))),
            observer_seat=torch.tensor(_seat_id(observation.seat)),
            street=torch.tensor(street_index + 1),
            current_actor=torch.tensor(_seat_id(state.current_actor)),
            pot=torch.tensor(float(state.pot)),
            hand_complete=torch.tensor(state.hand_complete),
            stacks=stacks,
            seat_mask=seat_mask,
            player_amounts=amounts,
            player_flags=flags,
            shown_cards=shown_cards,
            blinds=blinds,
            history_categories=categories,
            history_amounts=history_amounts,
            history_mask=mask,
        )
