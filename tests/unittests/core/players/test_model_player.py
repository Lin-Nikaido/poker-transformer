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
from torch import nn

from poker.core.players.model_player import ModelPlayer
from poker.core.types.actions import ActionKind
from poker.core.types.encoded_observation import EncodedObservation
from tests.mockups.ids import mock_uuid
from tests.mockups.models import MockEncoder
from tests.mockups.models import MockModel
from tests.mockups.models import make_request


@pytest.mark.asyncio
async def test_players_share_updated_weights_without_sharing_random_state(
    mock_encoder: MockEncoder,
) -> None:
    model = MockModel()
    first = ModelPlayer(
        player_id=mock_uuid(1), model=model, encoder=mock_encoder, seed=7
    )
    second = ModelPlayer(
        player_id=mock_uuid(1), model=model, encoder=mock_encoder, seed=7
    )
    request = make_request(
        legal_kinds=(ActionKind.FOLD, ActionKind.CALL, ActionKind.RAISE)
    )
    optimizer = torch.optim.SGD(model.parameters(), lr=1)
    model.logits[0].backward()
    optimizer.step()
    optimizer.zero_grad()

    assert first.model is second.model is model
    assert first.model.logits[0].item() == -1
    global_rng = torch.random.get_rng_state().clone()
    first_choices = [
        (await first.select_action(request=request)).policy_trace.action_index
        for _ in range(12)
    ]
    second_choices = [
        (await second.select_action(request=request)).policy_trace.action_index
        for _ in range(12)
    ]
    assert first_choices == second_choices
    assert torch.equal(global_rng, torch.random.get_rng_state())
    assert model.training is True
    assert model.logits.grad is None


@pytest.mark.parametrize(
    ("action_index", "kind", "expected_target"),
    (
        (5, ActionKind.BET, Decimal("4.8")),
        (11, ActionKind.RAISE, Decimal("3")),
    ),
)
@pytest.mark.asyncio
async def test_resolves_sampled_raise_and_preserves_policy_trace(
    action_index: int,
    kind: ActionKind,
    expected_target: Decimal,
    mock_encoder: MockEncoder,
) -> None:
    model = MockModel()
    with torch.no_grad():
        model.logits.fill_(-1000)
        model.logits[action_index] = 0
    player = ModelPlayer(
        player_id=mock_uuid(1), model=model, encoder=mock_encoder, seed=7
    )

    request = make_request(legal_kinds=(kind,))
    if kind is ActionKind.BET:
        request.observation.public_state.pot = Decimal("6")
        for other in request.observation.public_state.players:
            other.street_bet = Decimal("0")
    decision = await player.select_action(request=request)

    assert decision.action.kind is kind
    assert decision.action.amount == expected_target
    assert decision.action.bet_size is None
    assert decision.policy_trace.action_index == action_index
    assert decision.policy_trace.log_probability == pytest.approx(0)
    assert decision.policy_trace.policy_version == "initial"
    assert decision.policy_trace.state_value == 2.5


@pytest.mark.asyncio
async def test_model_player_rejects_another_players_request(
    mock_encoder: MockEncoder,
) -> None:
    player = ModelPlayer(
        player_id=mock_uuid(2), model=MockModel(), encoder=mock_encoder, seed=7
    )
    with pytest.raises(ValueError, match="another player"):
        await player.select_action(
            request=make_request(legal_kinds=(ActionKind.CALL,))
        )


@pytest.mark.asyncio
async def test_model_player_rejects_empty_legal_mask(
    mock_encoder: MockEncoder,
) -> None:
    player = ModelPlayer(
        player_id=mock_uuid(1), model=MockModel(), encoder=mock_encoder, seed=7
    )
    with pytest.raises(ValueError, match="at least one legal"):
        await player.select_action(request=make_request(legal_kinds=()))


class InvalidModel(nn.Module):
    def __init__(
        self,
        *,
        output: torch.Tensor,
    ) -> None:
        super().__init__()
        self.output = output

    def forward(
        self,
        *,
        observation: EncodedObservation,
    ) -> torch.Tensor:
        return self.output + observation.matrix.sum() * 0


@pytest.mark.parametrize(
    "output",
    (torch.zeros(5), torch.zeros(1, 15), torch.full((15,), float("nan"))),
)
@pytest.mark.asyncio
async def test_model_player_rejects_invalid_model_output(
    output: torch.Tensor,
    mock_encoder: MockEncoder,
) -> None:
    player = ModelPlayer(
        player_id=mock_uuid(1),
        model=InvalidModel(output=output),
        encoder=mock_encoder,
        seed=7,
    )
    with pytest.raises(ValueError, match="logit"):
        await player.select_action(
            request=make_request(legal_kinds=(ActionKind.CALL,))
        )


@pytest.mark.asyncio
async def test_model_player_owns_supplied_module_and_masks_illegal_actions(
    mock_encoder: MockEncoder,
) -> None:
    model = MockModel()
    player = ModelPlayer(
        player_id=mock_uuid(1), model=model, encoder=mock_encoder, seed=7
    )

    decision = await player.select_action(
        request=make_request(legal_kinds=(ActionKind.CALL,))
    )

    assert player.model is model
    assert decision.action.kind is ActionKind.CALL
    assert decision.policy_trace.action_index == 2
    assert decision.policy_trace.log_probability == pytest.approx(0)
    assert model.logits.grad is None
