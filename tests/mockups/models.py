# Copyright (c) 2026 YourIndependence. All rights reserved.
#
# This software is the confidential and proprietary information of
# YourIndependence. Unauthorized copying, distribution,
# modification, or use outside the organization is strictly prohibited.
#
# For internal use only.
# developer team.
"""Reusable deterministic poker test doubles."""

from __future__ import annotations

from decimal import Decimal

import pytest
import torch
from torch import nn

from poker.core.encoding.observation_encoder import ObservationEncoder
from poker.core.types.actions import ActionHistory
from poker.core.types.actions import ActionKind
from poker.core.types.cards import Card
from poker.core.types.cards import CardRank
from poker.core.types.cards import Hand
from poker.core.types.cards import Suit
from poker.core.types.decisions import DecisionRequest
from poker.core.types.encoded_observation import EncodedObservation
from poker.core.types.legal_actions import LegalActions
from poker.core.types.player import PublicPlayerState
from poker.core.types.policy_output import PolicyOutput
from poker.core.types.primitives import Seat
from poker.core.types.primitives import Street
from poker.core.types.table import PlayerObservation
from poker.core.types.table import TableState
from tests.mockups.ids import mock_uuid


@pytest.fixture
def mock_encoder() -> MockEncoder:
    """Create an encoder consuming only the player's observation."""
    return MockEncoder()


class MockEncoder(ObservationEncoder):
    pass


class MockModel(nn.Module):
    def __init__(self) -> None:
        super().__init__()
        self.logits = nn.Parameter(torch.arange(15, dtype=torch.float32))

    def forward(
        self,
        *,
        observation: EncodedObservation,
    ) -> PolicyOutput:
        return PolicyOutput(
            self.logits + observation.matrix.sum() * 0, torch.tensor(2.5)
        )


def make_request(*, legal_kinds: tuple[ActionKind, ...]) -> DecisionRequest:
    return DecisionRequest(
        player_id=mock_uuid(1),
        hand_id=mock_uuid(100),
        revision=0,
        observation=PlayerObservation(
            seat=Seat.UTG,
            private_hand=Hand(
                cards=(
                    Card(rank=CardRank.ACE, suit=Suit.SPADES),
                    Card(rank=CardRank.KING, suit=Suit.SPADES),
                )
            ),
            public_state=TableState(
                street=Street.PREFLOP,
                pot=Decimal("1.5"),
                current_actor=Seat.UTG,
                players=tuple(
                    PublicPlayerState(
                        seat=seat,
                        stack=Decimal("100"),
                        street_bet=(
                            Decimal("0.5")
                            if seat is Seat.SB
                            else Decimal("1")
                            if seat is Seat.BB
                            else Decimal("0")
                        ),
                    )
                    for seat in Seat
                ),
                community_cards=(),
                action_history=ActionHistory(),
            ),
        ),
        legal_actions=LegalActions(
            action_kinds=legal_kinds,
            minimum_bet_or_raise_to=(
                Decimal("2")
                if any(
                    kind in legal_kinds
                    for kind in (ActionKind.BET, ActionKind.RAISE)
                )
                else None
            ),
            maximum_bet_or_raise_to=(
                Decimal("100")
                if any(
                    kind in legal_kinds
                    for kind in (ActionKind.BET, ActionKind.RAISE)
                )
                else None
            ),
        ),
    )
