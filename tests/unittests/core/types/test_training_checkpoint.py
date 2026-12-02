# Copyright (c) 2026 YourIndependence. All rights reserved.

import pytest
from pydantic import ValidationError

from poker.core.types.training import TrainingCheckpoint


def test_checkpoint_rejects_missing_fields() -> None:
    with pytest.raises(ValidationError):
        TrainingCheckpoint.model_validate({"format_version": 1, "epoch": 1})
