# Copyright (c) 2026 YourIndependence. All rights reserved.
#
# This software is the confidential and proprietary information of
# YourIndependence. Unauthorized copying, distribution,
# modification, or use outside the organization is strictly prohibited.
#
# For internal use only.
# developer team.
"""Register reusable mock fixtures for isolated poker tests."""

pytest_plugins = (
    "tests.mockups.game",
    "tests.mockups.models",
    "tests.mockups.console",
    "tests.mockups.play",
)
