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
from poker.core.types.cards import Card
from poker.core.types.cards import CardRank
from poker.core.types.cards import Hand
from poker.core.types.cards import Suit
from poker.core.types.primitives import Seat
from poker.core.types.primitives import Street
from tests.mockups.models import make_request


def test_empty_history_yields_current_row_and_padding() -> None:
    observation = make_request(legal_kinds=(ActionKind.CALL,)).observation
    encoded = ObservationEncoder().encode(observation=observation)
    assert encoded.matrix.shape == (128, 243)
    assert encoded.mask.tolist() == [True] + [False] * 127
    row = encoded.matrix[0]
    assert row[:52].nonzero().flatten().tolist() == [47, 51]
    assert row[208:214].tolist() == [1, 0, 0, 0, 0, 0]
    assert row[214:218].tolist() == [1, 0, 0, 0]
    assert row[218].item() == 1.5
    assert row[219:225].tolist() == [100] * 6
    assert not row[237:].any()
    assert not encoded.matrix[1:].any()


def test_history_order_and_current_row() -> None:
    observation = make_request(legal_kinds=(ActionKind.CALL,)).observation
    state = observation.public_state
    state.players = tuple(reversed(state.players))
    for index, player in enumerate(state.players):
        player.stack = Decimal(index + 1)
    state.action_history.preflop.append(
        ActionHistoryEntry(
            actor=Seat.BB,
            action=Action(kind=ActionKind.RAISE, amount=Decimal("3")),
        )
    )
    encoded = ObservationEncoder().encode(observation=observation)
    assert encoded.mask.tolist() == [True, True] + [False] * 126
    assert encoded.matrix[0, 208:214].tolist() == [0, 0, 0, 0, 0, 1]
    assert encoded.matrix[0, 237:243].tolist() == [0, 0, 0, 0, 1, 3]
    assert encoded.matrix[1, 208:214].tolist() == [1, 0, 0, 0, 0, 0]
    assert encoded.matrix[0, 219:225].tolist() == [6, 5, 4, 3, 2, 1]
    assert not encoded.matrix[1, 237:].any()


def test_history_truncation_preserves_current_row() -> None:
    observation = make_request(legal_kinds=(ActionKind.CALL,)).observation
    observation.public_state.action_history.preflop = [
        ActionHistoryEntry(
            actor=Seat.UTG,
            action=Action(kind=ActionKind.CALL, amount=Decimal(index)),
        )
        for index in range(130)
    ]
    encoded = ObservationEncoder().encode(observation=observation)
    assert encoded.mask.all()
    assert encoded.matrix[:127, 242].tolist() == list(range(3, 130))
    assert not encoded.matrix[127, 237:].any()


def test_board_streets_are_independently_encoded() -> None:
    observation = make_request(legal_kinds=(ActionKind.CALL,)).observation
    state = observation.public_state
    state.street = Street.RIVER
    state.community_cards = tuple(
        Card(rank=rank, suit=Suit.CLUBS)
        for rank in (
            CardRank.DEUCE,
            CardRank.THREE,
            CardRank.FOUR,
            CardRank.FIVE,
            CardRank.SIX,
        )
    )
    row = ObservationEncoder().encode(observation=observation).matrix[0]
    assert row[52:104].nonzero().flatten().tolist() == [0, 4, 8]
    assert row[104:156].nonzero().flatten().tolist() == [12]
    assert row[156:208].nonzero().flatten().tolist() == [16]


def test_future_data_and_incomplete_table_are_rejected() -> None:
    observation = make_request(legal_kinds=(ActionKind.CALL,)).observation
    observation.public_state.action_history.flop.append(
        ActionHistoryEntry(actor=Seat.BB, action=Action(kind=ActionKind.CHECK))
    )
    with pytest.raises(ValueError, match="future"):
        ObservationEncoder().encode(observation=observation)
    observation.public_state.action_history.flop.clear()
    observation.public_state.community_cards = (
        observation.private_hand.cards[0],
    )
    with pytest.raises(ValueError, match="Community"):
        ObservationEncoder().encode(observation=observation)
    observation.public_state.community_cards = ()
    observation.public_state.players = observation.public_state.players[:2]
    with pytest.raises(ValueError, match="six"):
        ObservationEncoder().encode(observation=observation)


def test_opponents_hidden_cards_do_not_change_encoding() -> None:
    observation = make_request(legal_kinds=(ActionKind.CALL,)).observation
    before = ObservationEncoder().encode(observation=observation)
    opponent = observation.public_state.players[1]
    opponent.shown_hand = Hand(
        cards=(
            Card(rank=CardRank.ACE, suit=Suit.CLUBS),
            Card(rank=CardRank.KING, suit=Suit.CLUBS),
        )
    )
    opponent.showed = False
    after = ObservationEncoder().encode(observation=observation)
    assert torch.equal(before.matrix, after.matrix)


def test_flags_and_action_street_order() -> None:
    observation = make_request(legal_kinds=(ActionKind.CALL,)).observation
    state = observation.public_state
    state.street = Street.FLOP
    state.players[2].is_folded = True
    state.players[5].is_all_in = True
    state.action_history.preflop.append(
        ActionHistoryEntry(actor=Seat.CO, action=Action(kind=ActionKind.FOLD))
    )
    state.action_history.flop.append(
        ActionHistoryEntry(actor=Seat.BB, action=Action(kind=ActionKind.CHECK))
    )
    encoded = ObservationEncoder().encode(observation=observation)
    assert encoded.matrix[:3, 214:218].tolist() == [
        [1, 0, 0, 0],
        [0, 1, 0, 0],
        [0, 1, 0, 0],
    ]
    assert encoded.matrix[0, 225:231].tolist() == [0, 0, 1, 0, 0, 0]
    assert encoded.matrix[0, 231:237].tolist() == [0, 0, 0, 0, 0, 1]
    assert encoded.matrix[0, 237:242].tolist() == [1, 0, 0, 0, 0]
    assert encoded.matrix[1, 237:242].tolist() == [0, 1, 0, 0, 0]
