"""CLI contract tests for the centralized validate CLI group.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import flext_infra
from flext_infra import FlextInfraCli
from tests import c, t, tm, u

if TYPE_CHECKING:
    from pathlib import Path


class TestsFlextInfraValidateCli:
    """Exercise the public validate CLI entrypoints."""

    @staticmethod
    def test_stub_validate_accepts_all_flag(tmp_path: Path) -> None:
        """Test stub validate accepts all flag."""
        workspace = tmp_path / "workspace"
        workspace.mkdir(parents=True, exist_ok=True)

        tm.that(
            FlextInfraCli.infra_main([
                "validate",
                "stub-validate",
                "--repository-root",
                str(workspace),
                "--all",
            ]),
            eq=0,
        )

    @staticmethod
    def test_stub_validate_help_returns_zero() -> None:
        """Test stub validate help returns zero."""
        tm.that(FlextInfraCli.infra_main(["validate", "stub-validate", "--help"]), eq=0)

    @flext_infra.FlextInfraTestRunner.nodes.fixture
    @staticmethod
    def namespace_project(tmp_path: Path) -> Path:
        """Create a package project whose own catalog declares one rule.

        Returns:
            The resulting ``Path``.

        """
        project = u.Tests.git_repository(tmp_path, name="namespace-contract")
        config_path = project / c.Infra.CODEMOD_CONFIG_RELPATH
        rules = config_path.parent / c.Cli.RULES_DIR_NAME
        rules.mkdir(parents=True)
        package = project / "src" / "namespace_contract"
        package.mkdir(parents=True)
        (project / c.PYPROJECT_FILENAME).write_text(
            '[project]\nname = "namespace-contract"\nversion = "1.0.0"\n'
            "dependencies = []\n",
            encoding="utf-8",
        )
        u.Tests.copy_tracked_mise_seeds(project)
        config_path.write_text(
            f"ruleDirs: [{c.Cli.RULES_DIR_NAME}]\n",
            encoding="utf-8",
        )
        (rules / "contract.yml").write_text(
            "id: namespace-contract\nlanguage: Python\nseverity: error\n"
            "message: Observed contract\nrule:\n  pattern: first($VALUE)\n",
            encoding="utf-8",
        )
        (package / c.Infra.INIT_PY).touch()
        (package / "probe.py").write_text(
            '"""Namespace contract fixture."""\n\n'
            "from __future__ import annotations\n\n"
            "class NamespaceContractProbe:\n"
            '    """Publication fixture."""\n\n'
            '__all__: list[str] = ["NamespaceContractProbe"]\n',
            encoding=c.DEFAULT_ENCODING,
        )
        return project

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_namespace_validate_passes_without_findings(
        namespace_project: Path,
    ) -> None:
        """Test namespace validate passes on a package without findings.

        An empty source tree is not evidence of conformance: the scan refuses
        it, so the passing case scans one real, rule-clean package module.
        """
        exit_code = FlextInfraCli.infra_main([
            "validate",
            "namespace",
            "--repository-root",
            str(namespace_project),
        ])

        tm.that(exit_code, eq=0)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_namespace_validate_exits_nonzero_for_rule_findings(
        namespace_project: Path,
        capsys: t.Tests.CaptureFixture[str],
    ) -> None:
        """Test namespace validate exits nonzero for the fixture's own rule."""
        module = namespace_project / "src" / "namespace_contract" / "probe.py"
        with module.open("a", encoding=c.DEFAULT_ENCODING) as source:
            source.write("first(1)\n")

        exit_code = FlextInfraCli.infra_main([
            "validate",
            "namespace",
            "--repository-root",
            str(namespace_project),
        ])

        tm.that(exit_code, eq=1)
        output = capsys.readouterr()
        tm.that(output.out + output.err, has="[namespace-contract]")
