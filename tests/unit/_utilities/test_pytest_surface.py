"""``u.Tests`` publishes pytest's own functions with their own contracts.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from importlib.metadata import entry_points

import flext_infra
from flext_infra import FlextInfraTestRunner, _utilities
from tests import c, tm


class TestsFlextInfraUtilitiesPytestSurface:
    """Both pytest fixture call forms keep pytest's runtime and static contract."""

    @flext_infra.FlextInfraTestRunner.nodes.fixture
    @staticmethod
    def bare_form_value() -> int:
        """Provide a value through the bare decorator form.

        Returns:
            The resulting ``int``.

        """
        return 1

    @flext_infra.FlextInfraTestRunner.nodes.fixture(
        scope="class", name="factory_form_value"
    )
    @staticmethod
    def factory_form() -> int:
        """Provide a renamed class-scoped value through the factory form.

        Returns:
            The resulting ``int``.

        """
        return 2

    @staticmethod
    def test_native_plugin_registration_resolves_by_its_owned_module() -> None:
        """Native metadata loads the hook exposed by the public utility owner."""
        module = _utilities.FlextInfraUtilitiesPytestPlugin.pytest_addoption.__module__
        name = FlextInfraTestRunner.pytest_plugin_name(module)
        (plugin,) = entry_points(
            group=c.Infra.PYTEST_PLUGIN_ENTRY_POINT_GROUP, name=name
        )
        tm.that(
            plugin.load().pytest_addoption
            is _utilities.FlextInfraUtilitiesPytestPlugin.pytest_addoption,
            truth=True,
        )

    @staticmethod
    def test_both_call_forms_register_pytest_fixtures(
        bare_form_value: int,
        factory_form_value: int,
    ) -> None:
        """Pytest resolves the bare and the renamed factory-form fixtures."""
        tm.that((bare_form_value, factory_form_value), eq=(1, 2))
