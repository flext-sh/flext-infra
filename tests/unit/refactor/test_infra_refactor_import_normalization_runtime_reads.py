"""Import-law engine: what the language never evaluates is never a runtime read.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from tests import FlextInfraTestRunner, c, m, r, t, tm, u
from tests.unit.refactor import TestsFlextInfraRefactorImportNormalizationSupport

if TYPE_CHECKING:
    from pathlib import Path


# Why (suite budget): every case materializes a real Git project and runs the
# Rope-backed import law over it; CI measured 3.17 s for one case against the
# 2 s ordinary budget (PR #3108).
@FlextInfraTestRunner.nodes.mark.slow
class TestsFlextInfraRefactorImportNormalizationRuntimeReads(
    TestsFlextInfraRefactorImportNormalizationSupport,
):
    """Deferred annotations, lazy bounds and bootstrap typing are not edges."""

    @classmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_only_a_cycle_of_the_requested_module_refuses_it(
        cls, tmp_path: Path
    ) -> None:
        """A module answers for its own cycle, however its path is spelled."""
        project, package = cls._project(tmp_path)
        source = '"""Cyclic."""\n\nimport demo_pkg.{0}\n\nVALUE = demo_pkg.{0}\n'
        for name, other in (("alpha", "beta"), ("beta", "alpha")):
            (package / f"{name}.py").write_text(
                source.format(other), encoding=c.DEFAULT_ENCODING
            )
        (package / "linked.py").symlink_to(package / "alpha.py")
        plain = '"""Handler."""\n'

        tm.ok(
            u.Infra.normalize_import_source(
                project_root=project, file_path=package / "handler.py", source=plain
            ),
            eq=plain,
        )
        for spelling in ("alpha.py", "_models/../alpha.py", "linked.py"):
            refused = u.Infra.normalize_import_source(
                project_root=project,
                file_path=package / spelling,
                source=source.format("beta"),
            )
            tm.fail(refused, has=str(["demo_pkg.alpha", "demo_pkg.beta"]))

    @classmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_rewrite_that_closes_a_cycle_is_refused(cls, tmp_path: Path) -> None:
        """The canonical import is refused when it makes the module cyclic."""
        project, package = cls._project(tmp_path)
        (package / "_models" / "record.py").write_text(
            "class DemoRecord:\n    pass\n", encoding=c.DEFAULT_ENCODING
        )
        publisher = package / "_models" / c.Infra.INIT_PY
        publisher.write_text(
            f"{publisher.read_text(encoding=c.DEFAULT_ENCODING)}\n"
            "import demo_pkg.handler\n",
            encoding=c.DEFAULT_ENCODING,
        )
        source = (
            '"""Handler."""\n\nfrom demo_pkg._models.record import DemoRecord\n\n'
            "VALUE = DemoRecord\n"
        )
        handler = package / "handler.py"
        handler.write_text(source, encoding=c.DEFAULT_ENCODING)

        refused = u.Infra.normalize_import_source(
            project_root=project, file_path=handler, source=source
        )

        tm.fail(refused, has=str(["demo_pkg._models", "demo_pkg.handler"]))

    @classmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_a_reader_failure_is_not_a_missing_module(
        cls, tmp_path: Path, monkeypatch: t.Tests.MonkeyPatch
    ) -> None:
        """A module the graph names is never reported absent by its reader."""
        project, package = cls._project(tmp_path)

        def unreadable() -> str:
            raise KeyError(c.Infra.INIT_PY)

        with u.Infra.open_project(project) as rope:
            resource = tm.not_none(
                u.Infra.resolve_resource_from_path(rope, package / c.Infra.INIT_PY)
            )
            monkeypatch.setattr(resource, "read", unreadable)
            graph, _ = u.Infra.requested_import_graph(rope, resources=(resource,))

            tm.that(package.name in graph, eq=True)
            tm.that(graph.get("demo_pkg.absent"), none=True)
            with FlextInfraTestRunner.nodes.raises(KeyError, match=c.Infra.INIT_PY):
                graph.get(package.name)

    @classmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_plan_reads_only_the_captured_source_population(
        cls,
        tmp_path: Path,
    ) -> None:
        """A tracked module outside the captured population never fails the plan.

        The workspace inventory lists every tracked module, scenario data
        included, while a run captures only its scan targets. The phase must
        agree with the captured population instead of demanding an
        observation the run never took.
        """
        project, package = cls._project(tmp_path)
        target = package / "consumer.py"
        target.write_text(
            "from demo_pkg._utilities import DemoHelper as imported\n"
            "value = imported.marker\n",
            encoding=c.DEFAULT_ENCODING,
        )
        scenario = project / c.Infra.DIR_TESTS / "fixtures" / "expected.py"
        scenario.parent.mkdir(parents=True, exist_ok=True)
        scenario.write_text("value = 1\n", encoding=c.DEFAULT_ENCODING)
        # Only tracked modules enter the workspace inventory.
        u.Tests.initialize_git_repo(project)
        paths = tm.ok(
            u.Infra.iter_python_files(
                m.Infra.SourceScanRequest(project_roots=(project,)),
            )
        )
        tm.that(scenario in tuple(paths), eq=True)
        sources = {
            state.path: tm.not_none(state.content).decode(c.DEFAULT_ENCODING)
            for state in (
                tm.ok(u.Cli.atomic_read_binary_file_state(path, required=True))
                for path in paths
                # The run population is the scan targets: scenario data never
                # enters its captured source view.
                if path != scenario
            )
        }
        with u.Infra.workspace_snapshot(project, (project,)) as snapshot:
            analysis = tm.ok(
                u.Infra.plan_import_normalization(
                    project,
                    (target,),
                    sources=sources,
                    declared_files=(),
                    snapshot=snapshot,
                )
            )
        tm.that(analysis, length=1)

    @classmethod
    def _family_module(
        cls, tmp_path: Path, letter: str, body: str
    ) -> tuple[Path, Path, str]:
        """Write one family member whose reverse letter is typing-only.

        Returns:
            The project root, the member path and its source.

        """
        project, package = cls._project(tmp_path)
        family = u.Infra.facade_families()[letter]
        directory = package / family.directory
        cls._lazy_init(directory, {"DemoDeclaration": ".declaration"})
        source = (
            "from __future__ import annotations\n"
            "from typing import TYPE_CHECKING, Protocol, runtime_checkable\n"
            "if TYPE_CHECKING:\n"
            "    from demo_pkg import m\n"
            f"{body}"
        )
        return project, directory / "declaration.py", source

    @classmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_nested_protocol_attribute_annotation_is_deferred(
        cls, tmp_path: Path
    ) -> None:
        """A Protocol never evaluates its annotations, even nested in a facade."""
        project, module, source = cls._family_module(
            tmp_path,
            "p",
            "class DemoDeclaration:\n"
            "    @runtime_checkable\n"
            "    class HasRecord(Protocol):\n"
            "        record: p.DemoRecord\n",
        )
        tm.ok(
            u.Infra.normalize_import_source(
                project_root=project, file_path=module, source=source
            ),
            eq=source,
        )

    @classmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_annotation_only_fragment_routes_its_dependent_facade(
        cls, tmp_path: Path
    ) -> None:
        """Own-family annotations use their declaring owner without a back-import."""
        project, package = cls._project(tmp_path)
        family = u.Infra.facade_families()["p"]
        cls._lazy_init(package, {"p": f".{family.module}"})
        directory = package / family.directory
        cls._lazy_init(directory, {"DemoDeclaration": ".base"})
        (package / f"{family.module}.py").write_text(
            f"from demo_pkg.{family.directory} import DemoDeclaration\n"
            "class DemoProtocols(DemoDeclaration): pass\n"
            "p = DemoProtocols\n__all__ = ['p']\n",
            encoding="utf-8",
        )
        source = (
            "from __future__ import annotations\n"
            "from typing import Protocol\n"
            "from demo_pkg import p\n"
            "class DemoDeclaration:\n"
            "    class Reader(Protocol):\n"
            "        def read(self, value: p.Reader) -> p.Reader: ...\n"
            "__all__ = ['DemoDeclaration']\n"
        )
        module = directory / "base.py"
        module.write_text(source, encoding="utf-8")
        normalized = tm.ok(
            u.Infra.normalize_import_source(
                project_root=project, file_path=module, source=source
            )
        )
        tm.that(normalized, lacks="from demo_pkg import p")
        tm.that(normalized, has="DemoDeclaration.Reader")
        module.write_text(normalized, encoding="utf-8")
        tm.ok(
            u.Infra.normalize_import_source(
                project_root=project, file_path=module, source=normalized
            ),
            eq=normalized,
        )

    @classmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_type_parameter_bound_is_lazy(cls, tmp_path: Path) -> None:
        """PEP 695 bounds are evaluated lazily, so they read nothing at runtime."""
        project, module, source = cls._family_module(
            tmp_path,
            "p",
            "class DemoDeclaration:\n"
            "    @runtime_checkable\n"
            "    class Converts(Protocol):\n"
            "        def to_model[U: p.DemoRecord](self, model: type[U]) -> U: ...\n",
        )
        tm.ok(
            u.Infra.normalize_import_source(
                project_root=project, file_path=module, source=source
            ),
            eq=source,
        )

    @classmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_type_alias_value_keeps_its_runtime_import(cls, tmp_path: Path) -> None:
        """An alias resolves when ``__value__`` is read, so its import must stay."""
        project, package = cls._project(tmp_path)
        directory = package / u.Infra.facade_families()["t"].directory
        cls._lazy_init(directory, {"DemoDeclaration": ".declaration"})
        source = (
            "from __future__ import annotations\n\n"
            "from demo_pkg import m\n\n\n"
            "class DemoDeclaration:\n"
            "    type Record = m.DemoRecord\n"
        )
        normalized = tm.ok(
            u.Infra.normalize_import_source(
                project_root=project,
                file_path=directory / "declaration.py",
                source=source,
            )
        )
        tm.that(normalized, lacks="TYPE_CHECKING")
        tm.that(normalized, has="import m")

    @classmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_function_local_annotation_is_never_evaluated(cls, tmp_path: Path) -> None:
        """A variable annotation inside a function body is never a runtime read."""
        project, module, source = cls._family_module(
            tmp_path,
            "t",
            "class DemoDeclaration:\n"
            "    @staticmethod\n"
            "    def narrow(value: str) -> str:\n"
            "        record: p.DemoRecord | None = None\n"
            "        return value if record is None else value\n",
        )
        tm.ok(
            u.Infra.normalize_import_source(
                project_root=project, file_path=module, source=source
            ),
            eq=source,
        )

    @classmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_runtime_reads_follow_the_current_candidate(cls, tmp_path: Path) -> None:
        """A deferred use must not hide a later runtime use of the same binding."""
        project, module, source = cls._family_module(
            tmp_path,
            "t",
            "class DemoDeclaration:\n"
            "    def accept(self, value: m.DemoRecord) -> None:\n"
            "        pass\n",
        )
        tm.ok(
            u.Infra.normalize_import_source(
                project_root=project, file_path=module, source=source
            ),
            eq=source,
        )
        tm.fail(
            u.Infra.normalize_import_source(
                project_root=project,
                file_path=module,
                source=source + "    RECORD = m.DemoRecord\n",
            ),
            has="forbidden reverse namespace import",
        )
        tm.ok(
            u.Infra.normalize_import_source(
                project_root=project, file_path=module, source=source
            ),
            eq=source,
        )

    @classmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_runtime_read_of_reverse_letter_still_fails(cls, tmp_path: Path) -> None:
        """A real runtime read of a reverse letter keeps failing loud."""
        project, module, source = cls._family_module(
            tmp_path,
            "t",
            "class DemoDeclaration:\n    RECORD = m.DemoRecord\n",
        )
        tm.fail(
            u.Infra.normalize_import_source(
                project_root=project, file_path=module, source=source
            ),
            has="forbidden reverse namespace import",
        )

    @classmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_type_checking_else_branch_is_a_runtime_read(cls, tmp_path: Path) -> None:
        """The ``else`` of a ``TYPE_CHECKING`` guard runs at import time."""
        project, module, source = cls._family_module(
            tmp_path,
            "t",
            "class DemoDeclaration:\n"
            "    if TYPE_CHECKING:\n"
            "        RECORD: type\n"
            "    else:\n"
            "        RECORD = m.DemoRecord\n",
        )
        tm.fail(
            u.Infra.normalize_import_source(
                project_root=project, file_path=module, source=source
            ),
            has="forbidden reverse namespace import",
        )

    @classmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_lazy_loader_typing_import_is_outside_its_boundary(
        cls, tmp_path: Path
    ) -> None:
        """The lazy loader is layer zero for runtime re-entry only."""
        project, package = cls._project(tmp_path)
        source = (
            "from __future__ import annotations\n"
            "from typing import TYPE_CHECKING\n"
            "if TYPE_CHECKING:\n"
            "    from demo_pkg import t\n"
            "class DemoLazy:\n"
            "    @staticmethod\n"
            "    def hooks(value: t.JsonValue) -> t.JsonValue:\n"
            "        return value\n"
        )
        tm.ok(
            u.Infra.normalize_import_source(
                project_root=project, file_path=package / "lazy.py", source=source
            ),
            eq=source,
        )

    @classmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_layer_zero_helper_with_foundation_imports_is_admitted(
        cls, tmp_path: Path
    ) -> None:
        """Foundation providers of an own helper are not own candidate edges."""
        project, package = cls._project(tmp_path)
        (package / "_settings.py").write_text(
            "from __future__ import annotations\n"
            "from typing import TYPE_CHECKING\n"
            "from pydantic import BaseModel, JsonValue\n"
            "class DemoSettings(BaseModel):\n"
            "    value: JsonValue = None\n"
            "__all__: list[str] = ['DemoSettings']\n",
            encoding="utf-8",
        )
        source = (
            "from __future__ import annotations\n"
            "from demo_pkg._settings import DemoSettings\n"
            "class DemoConfig(DemoSettings):\n"
            "    pass\n"
        )
        normalized = tm.ok(
            u.Infra.normalize_import_source(
                project_root=project, file_path=package / "_config.py", source=source
            )
        )
        tm.that(normalized, has="DemoSettings")
        tm.that(normalized, lacks="from demo_pkg import")

    @classmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_tests_fail_is_the_result_matcher(cls) -> None:
        """``u.Tests.fail`` validates a failed result; pytest's outcome never wins."""
        tm.that(tm.fail(r[int].fail("boom"), has="boom"), eq="boom")
