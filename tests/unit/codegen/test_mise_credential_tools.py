"""Secret-bound toolchain tools (FLEXT ADR-025 amendment 2026-12-12, item 2).

A tool that needs a secret declares its one credential variable. The generated
``mise install`` provisions it, and the reality proof checks it, only while that
variable is non-empty; otherwise it is reported NOT EXECUTED and blocks nothing.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import shutil
from pathlib import Path
from typing import Annotated

import flext_infra
from flext_infra import config
from tests import c, m, t, tm, u


class TestsFlextInfraMiseCredentialTools:
    """Public behavior of secret-bound tools in the toolchain contract."""

    TOOL = "secret-bound-tool"
    SELECTOR = "github:example/secret-bound-tool"
    VARIABLE = "FLEXT_SECRET_BOUND_TOOL_TOKEN"

    class InstallRenderContext(m.Value):
        """Declared inputs of the generated tool installation."""

        toolchain: Annotated[
            m.Infra.ToolchainSpec,
            m.Field(description="Declared toolchain with a secret-bound tool"),
        ]
        install_tools: Annotated[
            tuple[str, ...],
            m.Field(description="Explicit [tools] keys the install provisions"),
        ]

    @classmethod
    def _entry(cls, **overrides: t.JsonValue) -> t.JsonMapping:
        """One secret-bound tool declaration in the configuration shape.

        Returns:
            The raw tool entry the toolchain model validates.

        """
        return {
            "name": cls.TOOL,
            "selector": cls.SELECTOR,
            "version": "latest",
            "form": "table",
            "credential_environment": cls.VARIABLE,
            "version_probe": {
                "binary": cls.TOOL,
                "arguments": ["--version"],
                "pattern": "^{version}$",
            },
            **overrides,
        }

    @staticmethod
    def _toolchain(*entries: t.JsonMapping) -> m.Infra.ToolchainSpec:
        """Validate the production toolchain with additional declarations.

        Returns:
            The validated toolchain.

        """
        declared = {
            name: value
            for name, value in config.Infra.codegen.toolchain.model_dump(
                mode="json"
            ).items()
            if name in m.Infra.ToolchainSpec.model_fields
        }
        declared["tools"] = [*declared["tools"], *entries]
        return u.Cli.config_decode(declared, m.Infra.ToolchainSpec)

    @classmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_secret_bound_tool_is_declared_and_projected(cls) -> None:
        """The tool stays a declared, locked key and projects its variable."""
        toolchain = cls._toolchain(cls._entry())

        tm.that(toolchain.mise_credential_tools, eq={cls.SELECTOR: cls.VARIABLE})
        tm.that(toolchain.mise_install_keys, has=cls.SELECTOR)
        tm.that(toolchain.tool_keys[cls.TOOL], eq=cls.SELECTOR)

    @classmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_declared_toolchain_has_no_dormant_tool_without_declaration(cls) -> None:
        """Only an explicit credential declaration makes a tool secret-bound."""
        toolchain = config.Infra.codegen.toolchain
        undeclared = {
            entry.selector or entry.name
            for entry in toolchain.tools
            if entry.credential_environment is None
        }

        tm.that(set(toolchain.mise_credential_tools) & undeclared, eq=set())

    @classmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "variable", ["lower_case", "1LEADING_DIGIT", "A-B"]
    )
    def test_malformed_credential_variable_fails_the_load(cls, variable: str) -> None:
        """A credential name that is not an environment variable is refused."""
        with flext_infra.FlextInfraTestRunner.nodes.raises(
            m.ValidationError, match="credential_environment"
        ):
            cls._toolchain(cls._entry(credential_environment=variable))

    @classmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_dependent_of_a_secret_bound_tool_must_share_its_variable(cls) -> None:
        """An always-installed tool cannot depend on a dormant one."""
        dependent = cls._entry(
            name="dependent-tool",
            selector="github:example/dependent-tool",
            depends=[cls.SELECTOR],
            credential_environment=None,
        )

        with flext_infra.FlextInfraTestRunner.nodes.raises(
            ValueError, match="same credential_environment"
        ):
            cls._toolchain(cls._entry(), dependent)

    @classmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_dormant_credentials_follow_the_variable(cls) -> None:
        """Empty or absent variables leave the tool dormant; a value executes it."""
        toolchain = cls._toolchain(cls._entry())
        unset: dict[str, str] = {}

        for environment in (unset, {cls.VARIABLE: ""}):
            tm.that(
                u.Infra.mise_dormant_credentials(toolchain.tools, environment),
                eq={cls.TOOL: cls.VARIABLE},
            )
        tm.that(
            u.Infra.mise_dormant_credentials(
                toolchain.tools, {cls.VARIABLE: "present"}
            ),
            eq={},
        )

    @classmethod
    def _install_project(cls, tmp_path: Path) -> m.Infra.ToolchainSpec:
        """Render the generated install with a recording Mise command.

        Returns:
            The toolchain whose installation was rendered.

        """
        toolchain = cls._toolchain(cls._entry())
        shutil.copyfile(
            u.Infra.codegen_templates_root(config.Infra.codegen)
            / "base"
            / "tool_bootstrap_recipe.j2",
            tmp_path / "tool_bootstrap_recipe.j2",
        )
        template = tmp_path / "install.j2"
        template.write_text(
            '{% from "tool_bootstrap_recipe.j2" import mise_install %}'
            "MISE_SHIMS_DIR := $(CURDIR)/data/shims\n"
            "setup:\n"
            "\t@set -eu; \\\n"
            '\t{{ mise_install("$(CURDIR)", install_tools, "printf \'%s\\\\n\'", '
            "credential_tools=toolchain.mise_credential_tools) }}\n",
            encoding=c.DEFAULT_ENCODING,
        )
        (tmp_path / "Makefile").write_text(
            tm.ok(
                u.Cli.template_render(
                    template,
                    cls.InstallRenderContext(
                        toolchain=toolchain,
                        install_tools=toolchain.mise_install_keys,
                    ),
                ),
            ),
            encoding=c.DEFAULT_ENCODING,
        )
        return toolchain

    @classmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_setup_reports_a_dormant_tool_not_executed(cls, tmp_path: Path) -> None:
        """An empty variable keeps the key out of the install and blocks nothing."""
        toolchain = cls._install_project(tmp_path)

        setup = tm.ok(
            u.Tests.run_isolated_make(
                ["--no-print-directory", "setup"],
                cwd=tmp_path,
                env={cls.VARIABLE: ""},
            ),
        )

        tm.that(
            u.Cli.process_succeeded(setup.outcome),
            eq=True,
            msg=setup.stdout + setup.stderr,
        )
        installed = setup.stdout.splitlines()
        tm.that(
            setup.stdout,
            has=f"toolchain: {cls.SELECTOR} NOT EXECUTED: {cls.VARIABLE} is empty",
        )
        tm.that(installed, lacks=cls.SELECTOR)
        tm.that(installed, has=toolchain.mise_selector)

    @classmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_setup_installs_the_tool_when_its_variable_is_set(
        cls, tmp_path: Path
    ) -> None:
        """A non-empty variable adds the key to the explicit install list."""
        toolchain = cls._install_project(tmp_path)

        setup = tm.ok(
            u.Tests.run_isolated_make(
                ["--no-print-directory", "setup"],
                cwd=tmp_path,
                private_env={cls.VARIABLE: t.SecretStr("present")},
            ),
        )

        tm.that(
            u.Cli.process_succeeded(setup.outcome),
            eq=True,
            msg=setup.stdout + setup.stderr,
        )
        installed = setup.stdout.splitlines()
        tm.that(setup.stdout, lacks="NOT EXECUTED")
        tm.that(installed, has=cls.SELECTOR)
        tm.that(installed, has=toolchain.mise_selector)
