"""Settings keep their declared environment contract.

The configuration dictionary is declared through the FLEXT typings owner
(``t.SettingsConfigDict``) instead of a direct ``pydantic_settings`` import;
this suite proves the runtime behavior those settings still promise.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from flext_infra import FlextInfraTestRunner
from tests import FlextInfraSettings, tm


class TestsFlextInfraSettingsConfig:
    """The composed settings keep prefix, strictness and immutability."""

    @staticmethod
    def test_runtime_settings_keep_their_environment_contract() -> None:
        """The composed settings still read the FLEXT_INFRA prefix, frozen."""
        declared = FlextInfraSettings.model_config
        tm.that(declared.get("env_prefix"), eq="FLEXT_INFRA_")
        tm.that(declared.get("env_nested_delimiter"), eq="__")
        tm.that(declared.get("frozen"), eq=True)

    @staticmethod
    def test_namespaced_settings_reject_an_undeclared_field() -> None:
        """``extra=forbid`` survives the move of ConfigDict to its typings owner."""
        with FlextInfraTestRunner.nodes.raises(ValueError):
            FlextInfraSettings(Infra={"not_a_field": True})


__all__: list[str] = ["TestsFlextInfraSettingsConfig"]
