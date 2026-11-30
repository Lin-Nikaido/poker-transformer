# Copyright (c) 2026 YourIndependence. All rights reserved.
#
# This software is the confidential and proprietary information of
# YourIndependence. Unauthorized copying, distribution,
# modification, or use outside the organization is strictly prohibited.
#
# For internal use only.
# developer team.
from decimal import Decimal

import pytest
import torch

from poker.core.encoding.observation_encoder import ObservationEncoder
from poker.core.types.actions import Action
from poker.core.types.actions import ActionHistoryEntry
from poker.core.types.actions import ActionKind
from poker.core.types.primitives import Seat
from poker.core.types.primitives import Street
from tests.mockups.models import make_request


def test_seat_order_and_history_padding() -> None:
    observation = make_request(legal_kinds=(ActionKind.CALL,)).observation
    observation.public_state.players = tuple(
        reversed(observation.public_state.players)
    )
    for index, player in enumerate(observation.public_state.players):
        player.stack = Decimal(index + 1)
    observation.public_state.action_history.preflop.append(
        ActionHistoryEntry(
            actor=Seat.UTG,
            action=Action(kind=ActionKind.CALL, amount=Decimal("1")),
        )
    )
    encoded = ObservationEncoder().encode(observation=observation)
    assert encoded.stacks.tolist() == [6, 5, 4, 3, 2, 1]
    assert encoded.seat_mask.tolist() == [True] * 6
    assert encoded.history_mask.sum().item() == 1
    assert encoded.history_mask[0].item()
    assert torch.count_nonzero(encoded.history_categories[1:]).item() == 0
    assert torch.count_nonzero(encoded.history_amounts[1:]).item() == 0


def test_future_history_is_rejected() -> None:
    observation = make_request(legal_kinds=(ActionKind.CALL,)).observation
    observation.public_state.action_history.flop.append(
        ActionHistoryEntry(actor=Seat.BB, action=Action(kind=ActionKind.CHECK))
    )
    with pytest.raises(ValueError, match="future"):
        ObservationEncoder().encode(observation=observation)


def test_history_retains_latest_128_in_order() -> None:
    observation = make_request(legal_kinds=(ActionKind.CALL,)).observation
    observation.public_state.action_history.preflop = [
        ActionHistoryEntry(
            actor=Seat.UTG,
            action=Action(kind=ActionKind.CALL, amount=Decimal(index)),
        )
        for index in range(130)
    ]
    encoded = ObservationEncoder().encode(observation=observation)
    assert encoded.history_mask.all().item()
    assert encoded.history_amounts.tolist() == list(range(2, 130))


def test_absent_seats_and_future_board() -> None:
    observation = make_request(legal_kinds=(ActionKind.CALL,)).observation
    observation.public_state.players = observation.public_state.players[:2]
    encoded = ObservationEncoder().encode(observation=observation)
    assert encoded.seat_mask.tolist() == [
        True,
        True,
        False,
        False,
        False,
        False,
    ]
    observation.public_state.street = Street.PREFLOP
    observation.public_state.community_cards = (
        observation.private_hand.cards[0],
    )
    with pytest.raises(ValueError, match="Community"):
        ObservationEncoder().encode(observation=observation)


def test_private_cards_and_public_fields_are_encoded() -> None:
    observation = make_request(legal_kinds=(ActionKind.CALL,)).observation
    encoded = ObservationEncoder().encode(observation=observation)
    assert encoded.private_cards.tolist() == [52, 48]
    assert encoded.community_cards.tolist() == [0] * 5
    assert encoded.pot.item() == 1.5
    assert encoded.player_amounts[4, 1].item() == 0.5
    assert encoded.stacks.tolist() == [100] * 6
    assert encoded.current_actor.item() == 1


def test_hidden_hand_is_not_encoded_as_shown() -> None:
    from poker.core.types.cards import Card
    from poker.core.types.cards import CardRank
    from poker.core.types.cards import Hand
    from poker.core.types.cards import Suit

    observation = make_request(legal_kinds=(ActionKind.CALL,)).observation
    opponent = observation.public_state.players[1]
    opponent.showed = False
    opponent.shown_hand = Hand(
        cards=(
            Card(rank=CardRank.ACE, suit=Suit.CLUBS),
            Card(rank=CardRank.KING, suit=Suit.CLUBS),
        )
    )
    hidden = ObservationEncoder().encode(observation=observation)
    assert hidden.shown_cards[1].tolist() == [0, 0]
    opponent.showed = True
    shown = ObservationEncoder().encode(observation=observation)
    assert shown.shown_cards[1].tolist() == [49, 45]


def test_exact_history_length_and_street_order() -> None:
    observation = make_request(legal_kinds=(ActionKind.CALL,)).observation
    state = observation.public_state
    state.street = Street.FLOP
    state.action_history.preflop = [
        ActionHistoryEntry(actor=Seat.UTG, action=Action(kind=ActionKind.CALL))
    ] * 127
    state.action_history.flop = [
        ActionHistoryEntry(actor=Seat.BB, action=Action(kind=ActionKind.CHECK))
    ]
    encoded = ObservationEncoder().encode(observation=observation)
    assert encoded.history_mask.sum().item() == 128
    assert encoded.history_categories[0, :2].tolist() == [1, 1]
    assert encoded.history_categories[127, :2].tolist() == [2, 6]
