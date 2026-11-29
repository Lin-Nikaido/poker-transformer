# Copyright (c) 2026 YourIndependence. All rights reserved.
#
# This software is the confidential and proprietary information of
# YourIndependence. Unauthorized copying, distribution,
# modification, or use outside the organization is strictly prohibited.
#
# For internal use only.
# developer team.
"""Deterministic UUID v4 values for tests."""

from uuid import UUID


def mock_uuid(index: int) -> UUID:
    """Return a stable UUID with version 4 bits for the supplied test index."""
    return UUID(int=index, version=4)
