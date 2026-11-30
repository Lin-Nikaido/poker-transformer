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

from poker.application.play.play_usecase import play_usecase
from poker.core.environment.rewards import calculate_terminal_rewards
from poker.core.game_runner.game_runner import GameRunner
from poker.core.learning.rollout_game_observer import RolloutGameObserver
from poker.core.players.human_player import HumanPlayer
from poker.core.players.model_player import ModelPlayer
from poker.core.types.primitives import Seat
from poker.infrastructure.game_engine.pokerkit_engine import PokerKitGameEngine
from tests.mockups.models import MockEncoder
from tests.mockups.play import FoldInput
from tests.mockups.play import FoldModel
from tests.mockups.play import Recorder


@pytest.mark.asyncio
async def test_human_and_five_models_share_engine_and_preserve_identity_across_hands(
    fold_input: FoldInput,
    recorder: Recorder,
    mock_encoder: MockEncoder,
) -> None:
    model = FoldModel().eval()
    game = GameRunner(engine=PokerKitGameEngine())
    human = HumanPlayer(action_source=fold_input)
    game.seat_player(
        player=human,
        table_seat=0,
    )
    model_players: list[ModelPlayer] = []
    for index in range(1, 6):
        model_player = ModelPlayer(
            model=model,
            encoder=mock_encoder,
            seed=index,
        )
        model_players.append(model_player)
        game.seat_player(
            player=model_player,
            table_seat=index,
        )
    recorder = recorder

    first = await play_usecase(game_runner=game, observer=recorder)
    assert first.hand_id.version == 4
    assert human.player_id.version == 4
    assert all(player.player_id.version == 4 for player in model_players)
    assert (
        len({human.player_id, *(player.player_id for player in model_players)})
        == 6
    )
    assert first.players[5].net_profit == Decimal("0.5")
    rewards = calculate_terminal_rewards(
        hand_result=first, initial_big_blind=Decimal("1")
    )
    assert rewards[model_players[3].player_id] == Decimal("-0.5")
    assert rewards[model_players[4].player_id] == Decimal("0.5")
    assert sum(rewards.values()) == 0
    assert recorder.decisions[0][1].policy_trace is None
    assert all(
        decision.policy_trace is not None
        for _, decision in recorder.decisions[1:]
    )
    assert all(
        player.hand is None
        for request, _ in recorder.decisions
        for player in request.observation.public_state.players
    )

    second = await play_usecase(game_runner=game)
    assert second.hand_id.version == 4
    assert second.hand_id != first.hand_id
    assert second.players[0].player_id == model_players[0].player_id
    assert second.players[5].player_id == human.player_id
    assert game.get_player(seat=Seat.BB).player_id == human.player_id
    assert sum(player.final_stack for player in second.players) == Decimal(
        "600"
    )
    assert sum(player.net_profit for player in second.players) == 0
    assert model.training is False


@pytest.mark.asyncio
async def test_rollout_observer_collects_model_decision_from_real_hand(
    mock_encoder: MockEncoder,
) -> None:
    game = GameRunner(engine=PokerKitGameEngine())
    model = FoldModel().eval()
    players = [
        ModelPlayer(model=model, encoder=mock_encoder, seed=index)
        for index in range(6)
    ]
    for index, player in enumerate(players):
        game.seat_player(player=player, table_seat=index)
    observer = RolloutGameObserver(
        learner_id=players[0].player_id, initial_big_blind=Decimal("1")
    )
    result = await game.run_hand(observer=observer)

    trajectory = observer.trajectories[0]
    assert trajectory.hand_id == result.hand_id
    assert trajectory.player_id == players[0].player_id
    assert trajectory.terminal_reward == Decimal("0")
    assert len(trajectory.decisions) == 1
    decision = trajectory.decisions[0]
    assert decision.request.player_id == players[0].player_id
    assert decision.decision.policy_trace is not None
    assert decision.decision.policy_trace.action_index == 0
    assert decision.action_mask[0]
    assert all(
        player.hand is None
        for player in decision.request.observation.public_state.players
    )
