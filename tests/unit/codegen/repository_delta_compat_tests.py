"""The removed deferred_instances key stays inert during its compat window.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from warnings import catch_warnings, simplefilter

from tests import m, tm


class TestsFlextInfraRepositoryDeltaCompat:
    """Accept the removed key with one deprecation and keep it inert."""

    @staticmethod
    def test_removed_deferred_instances_validates_with_a_warning() -> None:
        """An older checkout declaring the key still validates, with a warning."""
        with catch_warnings(record=True) as caught:
            simplefilter("always")
            declaration = m.Infra.RepositoryDeltaSpec.model_validate({
                "deferred_instances": ["config", "settings"],
            })
        tm.that(
            any(
                issubclass(item.category, DeprecationWarning) for item in caught
            ),
            eq=True,
        )
        with catch_warnings():
            simplefilter("ignore", DeprecationWarning)
            tm.that(declaration.deferred_instances, eq=("config", "settings"))

    @staticmethod
    def test_absent_deferred_instances_validates_without_a_warning() -> None:
        """No declaration means no deprecation during validation."""
        with catch_warnings(record=True) as caught:
            simplefilter("always")
            m.Infra.RepositoryDeltaSpec.model_validate({})
        tm.that(
            [
                item
                for item in caught
                if issubclass(item.category, DeprecationWarning)
            ],
            eq=[],
        )
