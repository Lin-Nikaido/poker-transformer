# Copyright (c) 2026 YourIndependence. All rights reserved.

"""Transformer model for the current poker decision."""

import torch
from torch import nn

from poker.core.encoding.observation_encoder import FEATURE_COUNT
from poker.core.encoding.observation_encoder import SEQUENCE_LENGTH
from poker.core.types.encoded_observation import EncodedObservation
from poker.core.types.policy_output import PolicyOutput


class PokerTransformer(nn.Module):
    """Predict action logits and state value from player-visible history."""

    def __init__(self) -> None:
        super().__init__()
        hidden_size = 64
        self.input_projection = nn.Linear(FEATURE_COUNT, hidden_size)
        self.position_embedding = nn.Embedding(SEQUENCE_LENGTH, hidden_size)
        layer = nn.TransformerEncoderLayer(
            d_model=hidden_size,
            nhead=4,
            dim_feedforward=128,
            dropout=0.0,
            batch_first=True,
        )
        self.transformer = nn.TransformerEncoder(layer, num_layers=2)
        self.action_head = nn.Linear(hidden_size, 15)
        self.value_head = nn.Linear(hidden_size, 1)

    def forward(
        self,
        *,
        observation: EncodedObservation,
    ) -> PolicyOutput:
        """Predict the current decision's logits and state value."""
        matrix, mask = observation.matrix, observation.mask
        if matrix.shape != (SEQUENCE_LENGTH, FEATURE_COUNT):
            raise ValueError("Invalid observation matrix shape")
        if mask.shape != (SEQUENCE_LENGTH,) or mask.dtype != torch.bool:
            raise ValueError("Invalid observation mask")
        length = int(mask.sum().item())
        if (
            length == 0
            or not bool(mask[:length].all())
            or bool(mask[length:].any())
        ):
            raise ValueError("Observation mask must be a nonempty prefix")
        if not bool(torch.isfinite(matrix[:length]).all()):
            raise ValueError("Valid observation rows must be finite")
        matrix = matrix.to(
            device=self.input_projection.weight.device,
            dtype=self.input_projection.weight.dtype,
        )
        mask = mask.to(device=matrix.device)
        matrix = matrix.masked_fill(~mask.unsqueeze(-1), 0)
        positions = torch.arange(SEQUENCE_LENGTH, device=matrix.device)
        inputs = self.input_projection(matrix) + self.position_embedding(
            positions
        )
        encoded = self.transformer(
            inputs.unsqueeze(0), src_key_padding_mask=(~mask).unsqueeze(0)
        )
        current = encoded[0, length - 1]
        return PolicyOutput(
            self.action_head(current), self.value_head(current).squeeze(-1)
        )
