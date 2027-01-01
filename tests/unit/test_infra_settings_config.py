"""Settings keep their declared environment contract.

The configuration dictionary is declared through ``FlextSettingsConfig``
instead of a direct ``pydantic_settings`` import; this suite proves the
runtime behavior those settings still promise.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from pathlib import Path

from tests import FlextInfraSettings, FlextInfraTestRunner, m, t, tm, u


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
        """``extra=forbid`` survives the move of ConfigDict to its settings owner."""
        with FlextInfraTestRunner.nodes.raises(ValueError):
            FlextInfraSettings(Infra={"not_a_field": True})

    @staticmethod
    def test_project_settings_template_reads_the_config_type_from_its_owner() -> None:
        """A generated project never names the retired ``t.SettingsConfigDict``."""
        template = (
            Path(__file__).parents[2]
            / "src/flext_infra/templates/project/base/src/_settings.py.j2"
        )
        context = m.RootModel[t.JsonDict].model_validate({
            "tooling_runtime": {"tool_options": {"ruff": {"line-length": 88}}},
            "package_name": "flext_demo",
            "class_stem": "FlextDemo",
            "config_base_module": "flext_core",
            "settings_base_class": "FlextSettings",
            "upstream": "flext_core",
            "year": 2026,
            "author_name": "FLEXT Team",
            "license": "MIT",
            "ns": "Demo",
            "dist": "flext-demo",
        })
        rendered = tm.ok(u.Cli.template_render(template, context))
        tm.that(rendered, has="ClassVar[FlextSettingsConfig.SettingsConfigDict]")
        tm.that(rendered, lacks="t.SettingsConfigDict")


__all__: list[str] = ["TestsFlextInfraSettingsConfig"]
