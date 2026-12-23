"""Public codemod gate evidence against the real ``refactor mod --check`` route.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from pathlib import Path

import flext_infra
from flext_infra.check import FlextInfraWorkspaceChecker
from flext_infra.gates import FlextInfraGatesCodemod
from tests import c, p, tm, u
from tests.unit.refactor.import_normalization_support import (
    TestsFlextInfraRefactorImportNormalizationSupport,
)


@flext_infra.FlextInfraTestRunner.nodes.mark.slow
class TestsFlextInfraCodemodGate(TestsFlextInfraRefactorImportNormalizationSupport):
    """Exercise the gate with a provisioned checkout per case."""

    _RULE_ID = "gate-demo"

    @classmethod
    def _pending_source(cls, project: Path, header: str = "") -> Path:
        u.Tests.declare_repr_contract(project, cls._RULE_ID)
        source = project / "sample.py"
        tm.ok(u.Cli.atomic_write_text_file(source, f"{header}VALUE = repr(1)\n"))
        return source

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_pending_contract_rewrite_blocks_the_gate(
        self,
        mod_workspace: Path,
    ) -> None:
        """A source a contract would rewrite blocks the gate and stays unchanged."""
        project = mod_workspace
        source = self._pending_source(project)
        before = source.read_text(encoding="utf-8")

        execution = u.Tests.run_gate_check(FlextInfraGatesCodemod, project, project)

        tm.fail(execution.result.passed)
        pending = tuple(
            issue
            for issue in execution.issues
            if issue.code == c.Infra.CODEMOD_PENDING_PUBLICATION_CODE
        )
        tm.that(len(pending), eq=1, msg=execution.raw_output)
        tm.ok(pending[0].file.endswith("sample.py"))
        tm.that(
            tuple(execution.result.errors),
            eq=tuple(issue.formatted for issue in execution.issues),
        )
        tm.that(source.read_text(encoding="utf-8"), eq=before)

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_clean_project_has_no_findings(
        self,
        mod_workspace: Path,
    ) -> None:
        """A project no contract would rewrite passes the gate."""
        project = mod_workspace
        u.Tests.declare_repr_contract(project, self._RULE_ID)
        tm.ok(u.Cli.atomic_write_text_file(project / "sample.py", ""))

        execution = u.Tests.run_gate_check(FlextInfraGatesCodemod, project, project)

        tm.that(execution.result.passed, eq=True, msg=execution.raw_output)
        tm.that(execution.issues, empty=True)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_missing_requested_file_cannot_be_deselected(
        mod_workspace: Path,
    ) -> None:
        """A requested file that does not exist fails before any check."""
        project = mod_workspace
        missing = project / "missing.py"
        gate = FlextInfraGatesCodemod(project)
        context = u.Tests.gate_context(project)

        with flext_infra.FlextInfraTestRunner.nodes.raises(FileNotFoundError):
            gate.check_files((missing,), project, context)

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_failed_prerequisite_ends_check_before_later_phases(
        self,
        mod_workspace: Path,
    ) -> None:
        """A prerequisite finding ends the verb; later gates are not executed."""
        project = mod_workspace
        self._pending_source(project, "import os\n")

        results = tm.ok(
            FlextInfraWorkspaceChecker(repository_root=project.parent).run_projects(
                [project.name],
                ["lint", "codemod"],
                u.Tests.gate_context(project.parent, project.parent / "reports"),
            ),
        )

        tm.fail(results[0].passed)
        tm.that(set(results[0].gates), eq={"lint"})

    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_invalid_contract_overlay_escapes_the_gate(
        self,
        mod_workspace: Path,
    ) -> None:
        """A check that fails without a pending source is a native failure."""
        project = mod_workspace
        u.Tests.declare_repr_contract(project, self._RULE_ID)
        (project / c.Infra.CODEMOD_ROPE_CONTRACTS_RELPATH).write_text(
            "rules:\n  - id: broken\n", encoding="utf-8"
        )
        gate = FlextInfraGatesCodemod(project)

        with flext_infra.FlextInfraTestRunner.nodes.raises(RuntimeError):
            gate.check(project, u.Tests.gate_context(project))

    _DEEP_IMPORT = "from demo_pkg._models.record import DemoRecord\n"

    @classmethod
    def _importing_module(cls, tmp_path: Path, source: str) -> tuple[Path, Path]:
        project, package = cls._project(tmp_path)
        (package / "_models" / "record.py").write_text(
            "class DemoRecord:\n    pass\n", encoding="utf-8"
        )
        module = package / "handler.py"
        tm.ok(u.Cli.atomic_write_text_file(module, source))
        return project, module

    @staticmethod
    def _check_file(project: Path, module: Path) -> p.Infra.GateExecution:
        gate = FlextInfraGatesCodemod(project)
        return gate.check_files((module,), project, u.Tests.gate_context(project))

    @classmethod
    def _deep_source(cls) -> str:
        return f'"""Handler."""\n\n{cls._DEEP_IMPORT}\nVALUE = DemoRecord\n'

    @classmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_requested_file_reports_the_canonical_import(cls, tmp_path: Path) -> None:
        """A rewritable import is reported on its line and the file is untouched."""
        source = cls._deep_source()
        project, module = cls._importing_module(tmp_path, source)
        canonical = tm.ok(
            u.Infra.normalize_import_source(
                project_root=project, file_path=module, source=source
            )
        )

        execution = cls._check_file(project, module)

        tm.fail(execution.result.passed)
        tm.that(len(execution.issues), eq=1, msg=execution.raw_output)
        issue = execution.issues[0]
        tm.that(issue.file, eq=module.relative_to(project).as_posix())
        tm.that(issue.line, eq=3)
        tm.that(issue.code, eq=c.Infra.CODEMOD_PENDING_PUBLICATION_CODE)
        rewritten = next(
            line for line in canonical.splitlines() if "DemoRecord" in line
        )
        tm.that(issue.message, has=rewritten)
        tm.that(module.read_text(encoding="utf-8"), eq=source)

    @classmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_requested_canonical_file_has_no_findings(cls, tmp_path: Path) -> None:
        """A module already in canonical form passes the per-file check."""
        project, module = cls._importing_module(tmp_path, '"""Handler."""\n')

        execution = cls._check_file(project, module)

        tm.that(execution.result.passed, eq=True, msg=execution.raw_output)
        tm.that(execution.issues, empty=True)

    @classmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_applying_the_normalized_source_clears_the_findings(
        cls, tmp_path: Path
    ) -> None:
        """The check applies the same law that rewrites the module."""
        source = cls._deep_source()
        project, module = cls._importing_module(tmp_path, source)
        canonical = tm.ok(
            u.Infra.normalize_import_source(
                project_root=project, file_path=module, source=source
            )
        )
        tm.ok(u.Cli.atomic_write_text_file(module, canonical))

        execution = cls._check_file(project, module)

        tm.that(execution.result.passed, eq=True, msg=execution.raw_output)
        tm.that(execution.issues, empty=True)

    @classmethod
    def _cyclic_project(cls, tmp_path: Path) -> tuple[Path, Path, Path]:
        """Add two modules that import each other beside an unrelated module.

        Returns:
            The project root, the unrelated module and one cyclic module.

        """
        project, module = cls._importing_module(tmp_path, '"""Handler."""\n')
        for name, other in (("alpha", "beta"), ("beta", "alpha")):
            tm.ok(
                u.Cli.atomic_write_text_file(
                    module.with_name(f"{name}.py"),
                    f'"""Cyclic."""\n\nimport demo_pkg.{other}\n\n'
                    f"VALUE = demo_pkg.{other}\n",
                )
            )
        return project, module, module.with_name("alpha.py")

    @classmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_requested_file_in_a_cycle_fails(cls, tmp_path: Path) -> None:
        """A module that belongs to a runtime cycle is refused with its members."""
        project, _unrelated, cyclic = cls._cyclic_project(tmp_path)

        execution = cls._check_file(project, cyclic)

        tm.fail(execution.result.passed)
        tm.that(len(execution.issues), eq=1, msg=execution.raw_output)
        tm.that(
            execution.issues[0].message, has=str(["demo_pkg.alpha", "demo_pkg.beta"])
        )

    @classmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_cycle_elsewhere_does_not_fail_the_requested_file(
        cls, tmp_path: Path
    ) -> None:
        """A cycle the requested module takes no part in is not its finding."""
        project, unrelated, _cyclic = cls._cyclic_project(tmp_path)

        execution = cls._check_file(project, unrelated)

        tm.that(execution.result.passed, eq=True, msg=execution.raw_output)
        tm.that(execution.issues, empty=True)

    @classmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_unreachable_module_is_not_read(cls, tmp_path: Path) -> None:
        """A module no import reaches cannot change the requested verdict."""
        project, module = cls._importing_module(tmp_path, '"""Handler."""\n')
        tm.ok(
            u.Cli.atomic_write_text_file(module.with_name("broken.py"), "import (\n")
        )

        execution = cls._check_file(project, module)

        tm.that(execution.result.passed, eq=True, msg=execution.raw_output)

    @classmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_rewrite_that_closes_a_cycle_fails(cls, tmp_path: Path) -> None:
        """The canonical import is refused when it makes the module cyclic."""
        project, module = cls._importing_module(tmp_path, cls._deep_source())
        publisher = module.with_name("_models") / "__init__.py"
        tm.ok(
            u.Cli.atomic_write_text_file(
                publisher,
                f"{publisher.read_text(encoding='utf-8')}\nimport demo_pkg.handler\n",
            )
        )
        graph, _modules = u.Infra.project_import_graph(project)
        tm.that(u.Infra.project_import_cycles(graph), empty=True)

        execution = cls._check_file(project, module)

        tm.fail(execution.result.passed)
        tm.that(len(execution.issues), eq=1, msg=execution.raw_output)
        tm.that(
            execution.issues[0].message,
            has=str(["demo_pkg._models", "demo_pkg.handler"]),
        )
