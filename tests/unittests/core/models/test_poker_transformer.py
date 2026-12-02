# Copyright (c) 2026 YourIndependence. All rights reserved.

import pytest
import torch

from poker.core.encoding.observation_encoder import ObservationEncoder
from poker.core.models.poker_transformer import PokerTransformer
from poker.core.players.model_player import ModelPlayer
from poker.core.types.actions import ActionKind
from poker.core.types.encoded_observation import EncodedObservation
from tests.mockups.ids import mock_uuid
from tests.mockups.models import make_request


def test_batched_predictions_match_single_observations() -> None:
    model = PokerTransformer().eval()
    observations = tuple(
        EncodedObservation(
            matrix=torch.randn(128, 243), mask=torch.arange(128) < length
        )
        for length in (1, 3)
    )
    batch = model.forward_batch(observations=observations)
    for index, observation in enumerate(observations):
        single = model(observation=observation)
        torch.testing.assert_close(
            batch.action_logits[index],
            single.action_logits,
            atol=1e-6,
            rtol=1e-5,
        )
        torch.testing.assert_close(
            batch.state_value[index], single.state_value, atol=1e-6, rtol=1e-5
        )


def test_output_shapes_and_gradients() -> None:
    model = PokerTransformer()
    observation = EncodedObservation(
        matrix=torch.zeros(128, 243),
        mask=torch.tensor([True] + [False] * 127),
    )
    output = model(observation=observation)
    assert output.action_logits.shape == (15,)
    assert output.state_value.shape == ()
    (output.action_logits.sum() + output.state_value).backward()
    assert model.input_projection.weight.grad is not None


def test_padding_is_ignored_and_current_row_is_used() -> None:
    torch.manual_seed(42)
    model = PokerTransformer().eval()
    matrix = torch.randn(128, 243)
    mask = torch.arange(128) < 3
    first = model(observation=EncodedObservation(matrix=matrix, mask=mask))
    changed = matrix.clone()
    changed[3:] = 10000
    second = model(observation=EncodedObservation(matrix=changed, mask=mask))
    torch.testing.assert_close(first.action_logits, second.action_logits)
    torch.testing.assert_close(first.state_value, second.state_value)
    changed[2, 219:225] += 20
    third = model(observation=EncodedObservation(matrix=changed, mask=mask))
    assert not torch.allclose(first.action_logits, third.action_logits)


def test_history_order_changes_output() -> None:
    torch.manual_seed(4)
    model = PokerTransformer().eval()
    matrix = torch.randn(128, 243)
    mask = torch.arange(128) < 3
    first = model(observation=EncodedObservation(matrix=matrix, mask=mask))
    swapped = matrix.clone()
    swapped[0], swapped[1] = matrix[1].clone(), matrix[0].clone()
    second = model(observation=EncodedObservation(matrix=swapped, mask=mask))
    assert not torch.allclose(first.action_logits, second.action_logits)


@pytest.mark.parametrize(
    "mask", [torch.zeros(128, dtype=torch.bool), torch.arange(128) == 1]
)
def test_invalid_mask_is_rejected(mask: torch.Tensor) -> None:
    with pytest.raises(ValueError, match="mask"):
        PokerTransformer()(
            observation=EncodedObservation(
                matrix=torch.zeros(128, 243), mask=mask
            )
        )


@pytest.mark.asyncio
async def test_model_player_uses_real_model_and_legal_mask() -> None:
    player = ModelPlayer(
        player_id=mock_uuid(1),
        model=PokerTransformer(),
        encoder=ObservationEncoder(),
        seed=1,
    )
    decision = await player.select_action(
        request=make_request(legal_kinds=(ActionKind.CALL,))
    )
    assert decision.action.kind is ActionKind.CALL
    assert decision.policy_trace is not None
    assert decision.policy_trace.action_index == 2
    assert decision.policy_trace.log_probability == pytest.approx(0)
