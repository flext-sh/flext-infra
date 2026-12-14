"""Readonly namespace contracts are proven by real checkers, never exempted.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import flext_infra
from flext_infra.gates import FlextInfraGatesPyrefly, FlextInfraGatesRuffLint
from tests import m, p, tm, u

if TYPE_CHECKING:
    from pathlib import Path


class TestsFlextInfraReadonlyNamespaceContract:
    """Validate readonly namespace contracts against real sources and checkers."""

    @staticmethod
    def _semantic_project(tmp_path: Path) -> Path:
        project = u.Tests.mk_project(
            tmp_path,
            "semantic-readonly",
            pyproject=(
                '[project]\nname = "semantic-readonly"\nversion = "0.0.0"\n'
                '[tool.ruff.lint]\nselect = ["N"]\n'
                '[tool.pyrefly]\nproject-includes = ["src/**/*.py"]\n'
                'search-path = ["src"]\npython-version = "3.13"\n'
            ),
        )
        package = project / "src" / "sample"
        package.mkdir(parents=True, exist_ok=True)
        (package / "__init__.py").write_text("", encoding="utf-8")
        (package / "contracts.py").write_text(
            "from __future__ import annotations\n"
            "from typing import Protocol, runtime_checkable\n\n"
            "class Contracts:\n"
            "    @runtime_checkable\n"
            "    class BranchSettings(Protocol):\n"
            "        @property\n"
            "        def encoding(self) -> str: ...\n\n"
            "    class Settings(Protocol):\n"
            "        @property\n"
            "        def branch(self) -> Contracts.BranchSettings: ...\n",
            encoding="utf-8",
        )
        (package / "settings.py").write_text(
            "from typing import Annotated\n"
            "from pydantic import BaseModel, Field\n\n"
            "class RuntimeSettings(BaseModel):\n"
            "    class BranchSettings(BaseModel):\n"
            "        encoding: Annotated[str, Field(description='Encoding')]"
            " = 'utf-8'\n\n"
            "    Branch: BranchSettings = Field(default_factory=BranchSettings)\n",
            encoding="utf-8",
        )
        return project

    @flext_infra.FlextInfraTestRunner.nodes.fixture
    @staticmethod
    def semantic_checker_context(tmp_path: Path) -> p.Infra.GateContext:
        """Prepare the semantic project's native checker runtime and reports.

        Returns:
            The gate context for the provisioned checkout.

        """
        project = TestsFlextInfraReadonlyNamespaceContract._semantic_project(tmp_path)
        u.Tests.provision_checkout(project)
        reports = tmp_path / "reports"
        reports.mkdir()
        return m.Infra.GateContext(repository_root=project, reports_dir=reports)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "write_branch", [False, True]
    )
    def test_real_checker_proves_producer_compatibility_and_readonly_assignment(
        semantic_checker_context: p.Infra.GateContext, *, write_branch: bool
    ) -> None:
        """A real checker proves structural return typing and prohibits writes."""
        project = semantic_checker_context.repository_root
        proof = project / "src" / "sample" / "proof.py"
        proof.write_text(
            (
                "from sample.contracts import Contracts\n\n"
                "def forbidden(value: Contracts.Settings, "
                "branch: Contracts.BranchSettings) -> None:\n"
                "    value.branch = branch\n"
                if write_branch
                else "from sample.contracts import Contracts\n"
                "from sample.settings import RuntimeSettings\n\n"
                "def compatible(value: RuntimeSettings) -> Contracts.BranchSettings:\n"
                "    return value.Branch\n"
            ),
            encoding="utf-8",
        )
        checked = FlextInfraGatesPyrefly(project).check_files(
            (proof,), project, semantic_checker_context
        )
        tm.that(checked.result.passed, eq=not write_branch, msg=checked.raw_output)
        if write_branch:
            tm.ok(any("read-only" in issue.message.lower() for issue in checked.issues))

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_protocol_getter_names_block_the_lint_gate(
        tmp_path: Path,
    ) -> None:
        """N802 blocks the lint gate even for a structurally read-only getter."""
        project = TestsFlextInfraReadonlyNamespaceContract._semantic_project(tmp_path)
        contracts = project / "src" / "sample" / "contracts.py"
        contracts.write_text(
            contracts.read_text(encoding="utf-8") + "\n        @property\n"
            "        def Branch(self) -> Contracts.BranchSettings: ...\n"
            "\n        def Unrelated(self) -> str: ...\n",
            encoding="utf-8",
        )
        context = m.Infra.GateContext(
            repository_root=tmp_path, reports_dir=tmp_path / "reports"
        )
        checked = FlextInfraGatesRuffLint(tmp_path).check_files(
            (contracts,), project, context
        )
        tm.that(checked.result.passed, eq=False)
        tm.that(
            sum(issue.code == "invalid-function-name" for issue in checked.issues),
            eq=2,
        )
