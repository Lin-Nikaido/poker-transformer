# Copyright (c) 2026 YourIndependence. All rights reserved.

"""PPO updates from learner-local terminal-reward trajectories."""

from dataclasses import dataclass
from math import isfinite

import torch

from poker.core.actions.action_options import get_action_mask
from poker.core.actions.action_options import get_action_options
from poker.core.models.poker_transformer import PokerTransformer
from poker.core.ports.observation_encoder import BaseObservationEncoder
from poker.core.types.rollout import RolloutEpisode


@dataclass(frozen=True)
class UpdateMetrics:
    """Summary of one policy optimization step."""

    decisions: int
    policy_loss: float
    value_loss: float
    entropy: float


class PpoUpdater:
    """Update the same model held by the learner."""

    def __init__(
        self,
        *,
        model: PokerTransformer,
        encoder: BaseObservationEncoder,
        learning_rate: float = 0.0003,
        clip: float = 0.2,
        value_coefficient: float = 0.5,
        entropy_coefficient: float = 0.01,
        update_epochs: int = 4,
        batch_size: int | None = None,
    ) -> None:
        if (
            learning_rate <= 0
            or not 0 < clip < 1
            or value_coefficient < 0
            or entropy_coefficient < 0
            or not all(
                isfinite(value)
                for value in (
                    learning_rate,
                    clip,
                    value_coefficient,
                    entropy_coefficient,
                )
            )
            or update_epochs <= 0
            or (batch_size is not None and batch_size <= 0)
        ):
            raise ValueError("Invalid PPO configuration")
        self.model = model
        self.encoder = encoder
        self.optimizer = torch.optim.Adam(model.parameters(), lr=learning_rate)
        self.clip = clip
        self.value_coefficient = value_coefficient
        self.entropy_coefficient = entropy_coefficient
        self.learning_rate = learning_rate
        self.update_epochs = update_epochs
        self.batch_size = batch_size

    def update(
        self,
        *,
        episodes: tuple[RolloutEpisode, ...],
        policy_version: str,
    ) -> UpdateMetrics:
        """Update the policy from completed, same-version learner decisions."""
        observations = []
        masks = []
        actions = []
        old_logs = []
        rewards = []
        advantages = []
        for episode in episodes:
            reward = float(episode.trajectory.terminal_reward)
            for record in episode.trajectory.decisions:
                trace = record.decision.policy_trace
                if trace is None or trace.policy_version != policy_version:
                    raise ValueError("Missing or mismatched policy trace")
                mask = record.action_mask
                if (
                    mask
                    != get_action_mask(
                        legal_actions=record.request.legal_actions
                    )
                    or len(mask) != len(get_action_options())
                    or trace.action_index >= len(mask)
                    or not mask[trace.action_index]
                    or record.decision.action.kind
                    != get_action_options()[trace.action_index].kind
                ):
                    raise ValueError("Invalid recorded action or mask")
                observations.append(
                    self.encoder.encode(observation=record.request.observation)
                )
                masks.append(mask)
                actions.append(trace.action_index)
                old_logs.append(trace.log_probability)
                rewards.append(reward)
                advantages.append(reward - trace.state_value)
        if not observations:
            raise ValueError("PPO requires at least one decision")
        for _ in range(self.update_epochs):
            policy_sum = value_sum = entropy_sum = 0.0
            for start in range(
                0, len(observations), self.batch_size or len(observations)
            ):
                end = min(
                    start + (self.batch_size or len(observations)),
                    len(observations),
                )
                output = self.model.forward_batch(
                    observations=tuple(observations[start:end])
                )
                device = output.action_logits.device
                masked = output.action_logits.masked_fill(
                    ~torch.tensor(
                        masks[start:end], dtype=torch.bool, device=device
                    ),
                    -torch.inf,
                )
                distribution = torch.distributions.Categorical(logits=masked)
                log_probs = distribution.log_prob(
                    torch.tensor(actions[start:end], device=device)
                )
                ratio = (
                    log_probs
                    - torch.tensor(old_logs[start:end], device=device)
                ).exp()
                advantage = torch.tensor(advantages[start:end], device=device)
                policy_loss = -torch.minimum(
                    ratio * advantage,
                    ratio.clamp(1 - self.clip, 1 + self.clip) * advantage,
                ).mean()
                value_loss = (
                    (
                        output.state_value
                        - torch.tensor(rewards[start:end], device=device)
                    )
                    .square()
                    .mean()
                )
                entropy = distribution.entropy().mean()
                loss = (
                    policy_loss
                    + self.value_coefficient * value_loss
                    - self.entropy_coefficient * entropy
                )
                self.optimizer.zero_grad()
                loss.backward()
                self.optimizer.step()
                size = end - start
                policy_sum += float(policy_loss.detach()) * size
                value_sum += float(value_loss.detach()) * size
                entropy_sum += float(entropy.detach()) * size
        return UpdateMetrics(
            len(actions),
            policy_sum / len(actions),
            value_sum / len(actions),
            entropy_sum / len(actions),
        )
