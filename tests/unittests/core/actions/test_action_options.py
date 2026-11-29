# Copyright (c) 2026 YourIndependence. All rights reserved.
#
# This software is the confidential and proprietary information of
# YourIndependence. Unauthorized copying, distribution,
# modification, or use outside the organization is strictly prohibited.
#
# For internal use only.
# developer team.
from poker.core.actions.action_options import get_action_mask
from poker.core.actions.action_options import get_action_options
from poker.core.types.actions import ActionKind
from poker.core.types.actions import BetSize
from poker.core.types.legal_actions import LegalActions


def test_action_options_have_stable_model_indices() -> None:
    options = get_action_options()
    assert [(action.kind, action.bet_size) for action in options] == [
        (ActionKind.FOLD, None),
        (ActionKind.CHECK, None),
        (ActionKind.CALL, None),
        *(
            (ActionKind.BET, size)
            for size in (
                BetSize.POT_20,
                BetSize.POT_50,
                BetSize.POT_80,
                BetSize.POT_100,
                BetSize.POT_150,
                BetSize.POT_200,
            )
        ),
        *(
            (ActionKind.RAISE, size)
            for size in (
                BetSize.POT_20,
                BetSize.POT_50,
                BetSize.POT_80,
                BetSize.POT_100,
                BetSize.POT_150,
                BetSize.POT_200,
            )
        ),
    ]


def test_action_mask_includes_only_legal_action_indices() -> None:
    mask = get_action_mask(
        legal_actions=LegalActions(
            action_kinds=(ActionKind.CHECK, ActionKind.RAISE)
        )
    )
    assert mask == (False, True, False, *(False,) * 6, *(True,) * 6)
