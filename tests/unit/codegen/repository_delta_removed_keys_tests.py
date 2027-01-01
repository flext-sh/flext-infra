"""The removed deferred_instances key is refused by the repository delta.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import pytest

from tests import c, m, u


class TestsFlextInfraRepositoryDeltaRemovedKeys:
    """Refuse a declaration of the removed lazy machinery."""

    @staticmethod
    def test_deferred_instances_is_refused() -> None:
        """A checkout still declaring the key fails validation by name."""
        with pytest.raises(c.ValidationError, match="deferred_instances"):
            u.Cli.config_decode(
                {"deferred_instances": ["config", "settings"]},
                m.Infra.RepositoryDeltaSpec,
            )
