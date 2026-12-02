# Copyright (c) 2026 YourIndependence. All rights reserved.

"""Recorded match evaluation statistics."""

from pydantic import BaseModel
from pydantic import ConfigDict


class MatchResult(BaseModel):
    """Profit in chips (one chip per big blind) and normal-approximation CI."""

    model_config = ConfigDict(frozen=True, allow_inf_nan=False)

    hands: int
    total_profit: float
    mean_profit: float
    standard_error: float | None
    confidence_interval_95: tuple[float, float] | None
    seat_counts: tuple[int, ...]
