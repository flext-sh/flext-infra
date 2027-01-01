"""Behavior of the FLEXT import-law engine on real package trees.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import sys
from typing import TYPE_CHECKING

from tests import FlextInfraTestRunner, FlextInfraTransformersSemantic, c, m, t, tm, u
from tests.unit.refactor import TestsFlextInfraRefactorImportNormalizationSupport

pytestmark = FlextInfraTestRunner.nodes.mark.slow

if TYPE_CHECKING:
    from pathlib import Path


class TestsFlextInfraImportPlanGraph(
    TestsFlextInfraRefactorImportNormalizationSupport,
):
    """Graph construction observed through the import planner's progress."""

    @classmethod
    def test_unchanged_import_plan_reads_one_graph(
        cls, tmp_path: Path, capsys: t.Tests.CaptureFixture[str]
    ) -> None:
        """A stable batch checks cycles on the graph it already reported."""
        project, package = cls._project(tmp_path)
        target = package / "consumer.py"
        target.write_text("value = 1\n", encoding=c.DEFAULT_ENCODING)
        with u.Infra.workspace_snapshot(project, (project,)) as snapshot:
            sources = {
                path: entry.text
                for path, entry in u.Infra.workspace_sources(snapshot).items()
            }
            capsys.readouterr()
            planned = u.Infra.plan_import_normalization(
                project,
                (target,),
                sources=sources,
                declared_files=(),
                snapshot=snapshot,
            )
            captured = capsys.readouterr()
        tm.that(tm.ok(planned), eq=())
        tm.that((captured.out + captured.err).count("import graph finish"), eq=1)

    @classmethod
    def test_batch_reuses_provider_scan_across_consumers(
        cls, tmp_path: Path, capsys: t.Tests.CaptureFixture[str]
    ) -> None:
        """A second reader of the same package must not rescan provider files."""
        project, package = cls._project(tmp_path)
        (package / "services" / "runner.py").write_text(
            "class DemoRunner:\n    pass\n\n__all__ = ['DemoRunner']\n",
            encoding=c.DEFAULT_ENCODING,
        )
        targets = (package / "consumer.py", package / "second.py")
        for target in targets:
            target.write_text(
                "from demo_pkg import DemoRunner\n\ninstance = DemoRunner()\n",
                encoding=c.DEFAULT_ENCODING,
            )
        with u.Infra.workspace_snapshot(project, (project,)) as snapshot:
            sources = {
                path: entry.text
                for path, entry in u.Infra.workspace_sources(snapshot).items()
            }
            scans: list[int] = []
            for batch in (targets[:1], targets):
                capsys.readouterr()
                plans = tm.ok(
                    u.Infra.plan_import_normalization(
                        project,
                        batch,
                        sources=sources,
                        declared_files=(),
                        snapshot=snapshot,
                    )
                )
                captured = capsys.readouterr()
                tm.that({plan.path for plan in plans}, eq=set(batch))
                for plan in plans:
                    tm.that(
                        tm.not_none(plan.desired_content).decode(c.DEFAULT_ENCODING),
                        has="from demo_pkg.services import DemoRunner",
                    )
                summary = next(
                    line
                    for line in (captured.out + captured.err).splitlines()
                    if "import publication scan summary" in line
                )
                tm.that(summary, has=f"consumers={len(batch)} ")
                scans.append(int(summary.partition("files-scanned=")[2].split()[0]))
        tm.that(scans[0], gt=0)
        tm.that(scans[1], eq=scans[0])


class TestsFlextInfraRefactorImportNormalization(
    TestsFlextInfraRefactorImportNormalizationSupport,
):
    """Each import-law rule observed through ``normalize_source``."""

    @classmethod
    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize("consumer", [False, True])
    def test_function_publication_never_routes_initializer_to_itself(
        cls, tmp_path: Path, *, consumer: bool
    ) -> None:
        """Static function exports keep their native owner inside its initializer."""
        project, package = cls._project(tmp_path)
        owner = package / "_utilities"
        cls._lazy_init(owner, {"inspect_value": ".inspection"})
        (owner / "inspection.py").write_text(
            "def inspect_value(value: str) -> str:\n    return value\n"
            "__all__ = ['inspect_value']\n",
            encoding=c.DEFAULT_ENCODING,
        )
        target = package / "consumer.py" if consumer else owner / c.Infra.INIT_PY
        before = (
            "from typing import TYPE_CHECKING\n"
            "if TYPE_CHECKING:\n"
            "    from demo_pkg._utilities.inspection import inspect_value\n"
        )
        normalized = tm.ok(
            u.Infra.normalize_import_source(
                project_root=project, file_path=target, source=before
            )
        )
        if consumer:
            tm.that(normalized, has="from demo_pkg._utilities import inspect_value")
        else:
            tm.that(normalized, eq=before)
            tm.ok(
                u.Infra.normalize_import_source(
                    project_root=project, file_path=target, source=before
                ),
                eq=before,
            )

    @classmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_import_plan_uses_working_sources_without_touching_physical_sources(
        cls,
        tmp_path: Path,
    ) -> None:
        """Working imports and lazy exports remain separate from physical sources."""
        project, package = cls._project(tmp_path)
        helper = package / "_utilities" / "helper.py"
        helper.write_text(
            "class DemoHelper:\n    marker = 'published'\n__all__ = ['DemoHelper']\n",
            encoding=c.DEFAULT_ENCODING,
        )
        target = package / "consumer.py"
        target.write_text("value = 'original'\n", encoding=c.DEFAULT_ENCODING)
        paths = tm.ok(
            u.Infra.iter_python_files(
                m.Infra.SourceScanRequest(project_roots=(project,)),
            )
        )
        states = tuple(
            tm.ok(u.Cli.atomic_read_binary_file_state(path, required=True))
            for path in paths
        )
        sources = {
            state.path: tm.not_none(state.content).decode(c.DEFAULT_ENCODING)
            for state in states
        }
        working = {
            **sources,
            target: (
                "from demo_pkg._utilities import DemoHelper as imported\n"
                "value = imported.marker\n"
            ),
        }
        frozen = dict(working)
        with u.Infra.workspace_snapshot(project, (project,)) as snapshot:
            analysis = tm.ok(
                u.Infra.plan_import_normalization(
                    project,
                    (target,),
                    sources=working,
                    declared_files=(),
                    snapshot=snapshot,
                )
            )
        tm.that(analysis, length=1)
        plan = analysis[0]
        tm.that(plan.before, eq=next(state for state in states if state.path == target))
        desired = tm.not_none(plan.desired_content).decode(c.DEFAULT_ENCODING)
        tm.that(desired, has="value = DemoHelper.marker")
        tm.that(desired, lacks="as imported")
        tm.that(working, eq=frozen)
        for state in states:
            tm.that(state.path.read_bytes(), eq=state.content)

    @classmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_own_import_alias_rewrites_only_bound_references(
        cls, tmp_path: Path
    ) -> None:
        """The published name replaces the alias without changing homonyms or data."""
        project, package = cls._project(tmp_path)
        helper = package / "_utilities" / "helper.py"
        helper.write_text(
            "class DemoHelper:\n    marker = 'published'\n__all__ = ['DemoHelper']\n",
            encoding="utf-8",
        )
        target = package / "consumer.py"
        normalized = cls._normalize(
            project,
            target,
            "from demo_pkg._utilities import DemoHelper as files\n"
            "value = files.marker\n"
            "literal = 'files'\n"
            "def sibling(files: str) -> str:\n    return files\n",
        )
        tm.that(normalized, lacks="as files")
        tm.that(normalized, has="value = DemoHelper.marker")
        tm.that(normalized, has="return files")
        tm.that(normalized, has="literal = 'files'")
        target.write_text(normalized, encoding="utf-8")
        result = tm.ok(
            u.Cli.run(
                (
                    sys.executable,
                    "-c",
                    (
                        "from demo_pkg.consumer import value, sibling, literal; "
                        "assert value == 'published'; assert sibling('local') == "
                        "'local'; "
                        "assert literal == 'files'"
                    ),
                ),
                m.Cli.RunRequest(
                    cwd=project,
                    env={"PYTHONPATH": str(package.parent)},
                ),
            )
        )
        tm.ok(u.Cli.process_succeeded(result.outcome))
        tm.ok(
            u.Infra.normalize_import_source(
                project_root=project,
                file_path=target,
                source=normalized,
            ),
            eq=normalized,
        )

    @classmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_own_import_alias_rejects_destination_capture(cls, tmp_path: Path) -> None:
        """A local canonical-name parameter cannot capture an imported reference.

        The refusal names the module, so a consumer can locate the collision.
        """
        project, package = cls._project(tmp_path)
        target = package / "consumer.py"
        source = (
            "from demo_pkg._utilities import DemoHelper as files\n"
            "def consumer(DemoHelper: str) -> str:\n    return files.marker\n"
        )
        target.write_text(source, encoding="utf-8")
        tm.fail(
            u.Infra.normalize_import_source(
                project_root=project,
                file_path=target,
                source=source,
            ),
            has=["destination is occupied", str(target.resolve())],
        )
        tm.that(target.read_text(encoding="utf-8"), eq=source)

    @classmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_runtime_promotion_rejects_reverse_namespace_edges(
        cls, tmp_path: Path
    ) -> None:
        """Runtime demand cannot authorize a higher self-namespace dependency."""
        project, package = cls._project(tmp_path)
        module = package / "models.py"
        source = (
            "from typing import TYPE_CHECKING\n"
            "if TYPE_CHECKING:\n"
            f"    from {package.name} import u\n"
            "value = u()\n"
        )
        module.write_text(source, encoding="utf-8")
        tm.fail(
            u.Infra.normalize_import_source(
                project_root=project, file_path=module, source=source
            ),
            has="forbidden reverse namespace import",
        )
        tm.that(module.read_text(encoding="utf-8"), eq=source)

    @classmethod
    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize("model", [False, True])
    def test_typing_guard_promotes_real_definition_time_imports(
        cls, tmp_path: Path, *, model: bool
    ) -> None:
        """A fresh consumer resolves evaluated generics and Pydantic annotations."""
        project, package = cls._project(tmp_path)
        module = package / ("models.py" if model else "consumer.py")
        declaration = (
            "from flext_core import m\n"
            "class Record(m.ContractModel):\n"
            "    value: Path = m.Field(description='Consumer path')\n"
            "value = Record(value=Path('consumer')).value\n"
            if model
            else "from flext_core import r\n"
            "value = r[tuple[Path, ...]].ok((Path('consumer'),)).unwrap()[0]\n"
        )
        source = (
            "from __future__ import annotations\n"
            "from typing import TYPE_CHECKING\n"
            "if TYPE_CHECKING:\n"
            "    from pathlib import Path, PurePath\n"
            + declaration
            + "def annotate(value: PurePath) -> PurePath:\n"
            "    return value\n"
        )
        normalized = cls._normalize(project, module, source)
        module.write_text(normalized, encoding="utf-8")
        result = tm.ok(
            u.Cli.run(
                (
                    sys.executable,
                    "-c",
                    (
                        f"from {package.name}.{module.stem} import value, annotate; "
                        "assert str(value) == 'consumer'; "
                        "assert annotate(value) == value"
                    ),
                ),
                m.Cli.RunRequest(
                    cwd=project,
                    env={"PYTHONPATH": str(package.parent)},
                ),
            )
        )
        tm.ok(u.Cli.process_succeeded(result.outcome))
        tm.ok(
            u.Infra.normalize_import_source(
                project_root=project, file_path=module, source=normalized
            ),
            eq=normalized,
        )

    @classmethod
    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize("own_provider", [False, True])
    def test_eager_root_dependencies_preserve_bootstrap_imports(
        cls,
        tmp_path: Path,
        *,
        own_provider: bool,
    ) -> None:
        """Bootstrap retains upstream providers, never an own layer-zero edge."""
        project, package = cls._project(tmp_path)
        initializer = package / "__init__.py"
        initializer.write_text(
            "from demo_pkg.loader import install\n"
            + initializer.read_text(encoding="utf-8"),
            encoding="utf-8",
        )
        (package / "loader.py").write_text(
            "from demo_pkg.bootstrap import Bootstrap\n\ninstall = Bootstrap\n",
            encoding="utf-8",
        )
        source = (
            "from demo_pkg._models import DemoRecord\n\n"
            "class Bootstrap(DemoRecord):\n    pass\n"
            if own_provider
            else "from flext_cli import m\n\n"
            "class Bootstrap(m.ContractModel):\n    pass\n"
        )
        target = package / "bootstrap.py"
        target.write_text(source, encoding="utf-8")
        if own_provider:
            tm.fail(
                u.Infra.normalize_import_source(
                    project_root=project,
                    file_path=target,
                    source=source,
                ),
                has="layer-zero module imports its own namespace",
            )
            tm.that(target.read_text(encoding=c.DEFAULT_ENCODING), eq=source)
            return
        tm.ok(
            u.Infra.normalize_import_source(
                project_root=project,
                file_path=target,
                source=source,
            ),
            eq=source,
        )

    @classmethod
    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize("captured", [False, True])
    @FlextInfraTestRunner.nodes.mark.parametrize(
        ("letter", "family"),
        [("r", None), ("u", None), ("m", "m"), ("p", "p"), ("t", "t")],
    )
    def test_upstream_capabilities_respect_publication_and_family_role(
        cls,
        tmp_path: Path,
        letter: str,
        family: str | None,
        *,
        captured: bool,
    ) -> None:
        """Absent root facets and a family's own primitives keep their provider."""
        project, package = cls._project(tmp_path)
        families = u.Infra.facade_families()
        cls._lazy_init(
            package,
            {name: f".{families[name].module}" for name in ("c", "m", "p", "t")},
        )
        parent = package if family is None else package / families[family].directory
        parent.mkdir(parents=True, exist_ok=True)
        target = parent / "declaration.py"
        source = f"from flext_cli import {letter}\nprimitive = {letter}\n"
        target.write_text(source, encoding=c.DEFAULT_ENCODING)
        if captured:
            with u.Infra.workspace_snapshot(project, (project,)) as snapshot:
                tm.that(
                    tm.ok(
                        u.Infra.plan_import_normalization(
                            project,
                            (target,),
                            sources={target: source},
                            declared_files=(),
                            snapshot=snapshot,
                        )
                    ),
                    eq=(),
                )
        else:
            tm.ok(
                u.Infra.normalize_import_source(
                    project_root=project,
                    file_path=target,
                    source=source,
                    sources={target: source},
                ),
                eq=source,
            )
        tm.that(target.read_text(encoding=c.DEFAULT_ENCODING), eq=source)

    @classmethod
    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize("destination", ["missing", "stale"])
    def test_declared_destination_precedes_initializer_projection(
        cls,
        tmp_path: Path,
        destination: str,
    ) -> None:
        """Normalize, generate and consume the same declaration without an old ABI."""
        u.Tests.run_native_callable(
            cls.scenario_declared_destination, tmp_path, destination
        )

    @classmethod
    def scenario_declared_destination(
        cls,
        tmp_path: Path,
        destination: str,
    ) -> None:
        """Exercise publication in the real native runner without pytest hooks."""
        project, package = u.Tests.create_lazy_init_workspace(tmp_path)
        cls._lazy_init(package, {"FlextTestProjectService": ".services.runner"})
        services = package / "services"
        services.mkdir()
        if destination == "stale":
            cls._lazy_init(services, {"OtherService": ".other"})
        declaration = services / "runner.py"
        declaration.write_text(
            "from __future__ import annotations\n\n"
            "class FlextTestProjectService:\n    pass\n\n"
            "__all__ = ['FlextTestProjectService']\n",
            encoding="utf-8",
        )
        module = package / "consumer.py"
        normalized = cls._normalize(
            project,
            module,
            f"from {package.name} import FlextTestProjectService\n\n"
            "instance = FlextTestProjectService()\n",
        )
        module.write_text(normalized, encoding="utf-8")
        tm.ok(
            FlextInfraTransformersSemantic.publish_semantic_file_plans(
                (),
                repository_root=project,
                options=m.Infra.SemanticPublicationOptions(projection_roots=(project,)),
            ),
        )
        result = tm.ok(
            u.Cli.run(
                (
                    sys.executable,
                    "-c",
                    (
                        f"from {package.name}.consumer import instance; "
                        f"from {package.name}.services import FlextTestProjectService; "
                        f"from {package.name}.services.runner import "
                        "FlextTestProjectService as provider; "
                        "assert type(instance) is FlextTestProjectService is provider"
                    ),
                ),
                m.Cli.RunRequest(
                    cwd=project,
                    env={"PYTHONPATH": str(package.parent)},
                ),
            ),
        )
        tm.ok(u.Cli.process_succeeded(result.outcome))

    @classmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_generic_bound_retains_its_declared_provider(
        cls,
        tmp_path: Path,
    ) -> None:
        """A generic bound resolves through its original public type provider."""
        project, package = cls._project(tmp_path)
        module = package / "generic_boundary.py"
        source = (
            "from flext_core import t\n\nclass Generic[T: t.JsonPayload]:\n    pass\n"
        )
        (package / "typings.py").write_text(
            "class LocalTypes:\n    type JsonPayload = str\n\nt = LocalTypes\n",
            encoding="utf-8",
        )
        normalized = tm.ok(
            u.Infra.normalize_import_source(
                project_root=project,
                file_path=module,
                source=source,
            )
        )
        module.write_text(normalized, encoding="utf-8")
        result = tm.ok(
            u.Cli.run(
                (
                    sys.executable,
                    "-c",
                    (
                        "from flext_core import t; "
                        "from demo_pkg.generic_boundary import Generic; "
                        "assert Generic.__type_params__[0].__bound__ is t.JsonPayload"
                    ),
                ),
                m.Cli.RunRequest(
                    cwd=project,
                    env={"PYTHONPATH": str(package.parent)},
                ),
            ),
        )
        tm.ok(u.Cli.process_succeeded(result.outcome))

    @classmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_facade_dependency_retains_its_external_provider(
        cls,
        tmp_path: Path,
    ) -> None:
        """The facade still loads a provider imported by one of its MRO parts."""
        project, package = cls._project(tmp_path)
        module = package / "provider_boundary.py"
        source = (
            "from flext_cli import u\n\n"
            "class Provider:\n"
            "    ADAPTER = u.type_adapter(str)\n"
        )
        module.write_text(source, encoding="utf-8")
        (package / "utilities.py").write_text(
            "from demo_pkg.provider_boundary import Provider\n\n"
            "class DemoUtilities(Provider):\n"
            "    pass\n\n"
            "u = DemoUtilities\n"
            "__all__ = ['u']\n",
            encoding="utf-8",
        )
        normalized = tm.ok(
            u.Infra.normalize_import_source(
                project_root=project,
                file_path=module,
                source=source,
            )
        )
        module.write_text(normalized, encoding="utf-8")
        result = tm.ok(
            u.Cli.run(
                (
                    sys.executable,
                    "-c",
                    (
                        "from demo_pkg import u\nassert u.ADAPTER.validate_python('x') "
                        "== "
                        "'x'"
                    ),
                ),
                m.Cli.RunRequest(
                    cwd=project,
                    env={"PYTHONPATH": str(package.parent)},
                ),
            ),
        )
        tm.ok(u.Cli.process_succeeded(result.outcome))

    @classmethod
    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize(
        "directory",
        tuple(family.directory for family in u.Infra.facade_families().values()),
    )
    def test_family_retains_external_model_and_utility_providers(
        cls,
        tmp_path: Path,
        directory: str,
    ) -> None:
        """The rewritten family still imports and validates with its real provider."""
        project, package = cls._project(tmp_path)
        family = package / directory
        family.mkdir(exist_ok=True)
        (family / "__init__.py").touch(exist_ok=True)
        module = family / "provider_boundary.py"
        source = (
            "from flext_cli import m, p, u\n\n"
            "ADAPTER: u.type_adapter[str] = u.type_adapter(str)\n"
        )
        normalized = tm.ok(
            u.Infra.normalize_import_source(
                project_root=project,
                file_path=module,
                source=source,
            )
        )
        module.write_text(normalized, encoding="utf-8")
        result = tm.ok(
            u.Cli.run(
                (
                    sys.executable,
                    "-c",
                    (
                        f"from demo_pkg.{directory}.provider_boundary import ADAPTER; "
                        "assert ADAPTER.validate_python('native-value') == "
                        "'native-value'"
                    ),
                ),
                m.Cli.RunRequest(
                    cwd=project,
                    env={"PYTHONPATH": str(package.parent)},
                ),
            ),
        )
        tm.ok(u.Cli.process_succeeded(result.outcome))

    @classmethod
    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize("stale_root_export", [False, True])
    def test_root_import_selects_declared_subpackage_owner(
        cls,
        tmp_path: Path,
        *,
        stale_root_export: bool,
    ) -> None:
        """A retired root export resolves to its declared public service owner."""
        project, package = cls._project(tmp_path)
        if stale_root_export:
            cls._lazy_init(package, {"DemoRunner": ".services.runner"})
        (package / "services" / "runner.py").write_text(
            "class DemoRunner:\n    pass\n\n__all__ = ['DemoRunner']\n",
            encoding="utf-8",
        )
        module = package / "consumer.py"
        normalized = cls._normalize(
            project,
            module,
            "from demo_pkg import DemoRunner\n\ninstance = DemoRunner()\n",
        )
        module.write_text(normalized, encoding="utf-8")
        result = tm.ok(
            u.Cli.run(
                (
                    sys.executable,
                    "-c",
                    (
                        "from demo_pkg.consumer import instance; "
                        "from demo_pkg.services import DemoRunner; "
                        "assert type(instance) is DemoRunner"
                    ),
                ),
                m.Cli.RunRequest(
                    cwd=project,
                    env={"PYTHONPATH": str(package.parent)},
                ),
            ),
        )
        tm.ok(u.Cli.process_succeeded(result.outcome))

    @classmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_forward_inline_import_is_hoisted(cls, tmp_path: Path) -> None:
        """A function-body import of a lower layer moves to the module block."""
        project, package = cls._project(tmp_path)
        normalized = cls._normalize(
            project,
            package / "services" / "worker.py",
            "from __future__ import annotations\n"
            "\n"
            "import json\n"
            "\n"
            "\n"
            "def run() -> str:\n"
            "    from demo_pkg._utilities import DemoHelper\n"
            "\n"
            "    return json.dumps(DemoHelper())\n",
        )

        tm.that(
            normalized, has="import json\nfrom demo_pkg._utilities import DemoHelper\n"
        )
        tm.that(normalized, lacks="    from demo_pkg._utilities import DemoHelper")

    @classmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_reverse_runtime_import_keeps_its_place(cls, tmp_path: Path) -> None:
        """A lower layer reading a higher layer at runtime keeps the import inline."""
        project, package = cls._project(tmp_path)
        source = (
            "from __future__ import annotations\n"
            "\n"
            "\n"
            "def run() -> object:\n"
            "    from demo_pkg import DemoApi\n"
            "\n"
            "    return DemoApi()\n"
        )
        result = u.Infra.normalize_import_source(
            project_root=project,
            file_path=package / "_utilities" / "bridge.py",
            source=source,
        )

        tm.ok(result, eq=source)

    @classmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_reverse_typing_import_moves_under_type_checking(
        cls,
        tmp_path: Path,
    ) -> None:
        """A reverse import read only in annotations moves under TYPE_CHECKING."""
        project, package = cls._project(tmp_path)
        normalized = cls._normalize(
            project,
            package / "_models" / "report.py",
            "from __future__ import annotations\n"
            "\n"
            "from demo_pkg.services import DemoRunner\n"
            "\n"
            "\n"
            "def describe(runner: DemoRunner) -> str:\n"
            "    return 'runner'\n",
        )

        tm.that(normalized, has="from typing import TYPE_CHECKING\n")
        tm.that(
            normalized,
            has="if TYPE_CHECKING:\n    from demo_pkg.services import DemoRunner\n",
        )

    @classmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_foreign_root_alias_binds_through_own_root(cls, tmp_path: Path) -> None:
        """A root alias imported from another namespace binds through its own root."""
        project, package = cls._project(tmp_path)
        normalized = cls._normalize(
            project,
            package / "services" / "worker.py",
            "from __future__ import annotations\n"
            "\n"
            "from flext_core import r\n"
            "from demo_pkg.typings import t\n"
            "\n"
            "\n"
            "def run(value: Sequence[str]) -> object:\n"
            "    return r.ok(value)\n",
        )

        tm.that(normalized, has="from demo_pkg import r\n")
        tm.that(normalized, has="from demo_pkg import t\n")
        tm.that(normalized, lacks="from flext_core import r")

    @classmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_settings_layer_module_keeps_upstream_letter_import(
        cls, tmp_path: Path
    ) -> None:
        """A settings-layer module keeps its upstream letters; own ones are later."""
        project, package = cls._project(tmp_path)
        source = (
            "from __future__ import annotations\n"
            "\n"
            "from flext_cli import m, u\n"
            "\n"
            "\n"
            "def run() -> object:\n"
            "    return m, u\n"
        )
        result = u.Infra.normalize_import_source(
            project_root=project,
            file_path=package / "_settings.py",
            source=source,
        )

        tm.ok(result, eq=source)

    @classmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_services_layer_module_binds_own_letters(cls, tmp_path: Path) -> None:
        """A services-layer module still binds upstream letters through its root."""
        project, package = cls._project(tmp_path)
        normalized = cls._normalize(
            project,
            package / "services" / "worker.py",
            "from __future__ import annotations\n"
            "\n"
            "from flext_cli import m, u\n"
            "\n"
            "\n"
            "def run() -> object:\n"
            "    return m, u\n",
        )

        tm.that(normalized, has="from demo_pkg import m, u\n")
        tm.that(normalized, lacks="from flext_cli import")


class TestsFlextInfraNamespaceImportNormalization(
    TestsFlextInfraRefactorImportNormalizationSupport,
):
    """Declared PEP 420 roots retain their regular publishing package identity."""

    @classmethod
    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize(
        "namespace", ["infra", "deployment_support"]
    )
    @FlextInfraTestRunner.nodes.mark.parametrize("parent", ["", "region"])
    def test_regular_publisher_under_declared_namespace(
        cls, tmp_path: Path, namespace: str, parent: str
    ) -> None:
        """Normalize captured imports without creating a namespace initializer."""
        project, _package = cls._project(tmp_path)
        declaration = u.Tests.project_spec("demo").model_copy(
            update={"repository_namespace_packages": (namespace,)}
        )
        tm.ok(
            u.Cli.yaml_dump(
                project / "config" / "codegen.yaml",
                {
                    "Infra": {
                        "codegen": {
                            "repository": {
                                "project": declaration.model_dump(mode="json"),
                            }
                        }
                    }
                },
            )
        )
        publisher = project / namespace / parent / "contracts"
        cls._lazy_init(publisher, {"DemoEntity": ".entity"})
        (publisher / "entity.py").write_text(
            "class DemoEntity:\n    pass\n__all__ = ['DemoEntity']\n",
            encoding=c.DEFAULT_ENCODING,
        )
        target = publisher / "consumer.py"
        settings = publisher / "settings.py"
        root_module = project / "entry.py"
        orphan = project / namespace / "orphan.py"
        undeclared = project / "undeclared"
        undeclared.mkdir()
        unowned = undeclared / "consumer.py"
        for path in (target, settings, root_module, orphan, unowned):
            path.write_text("value = 'physical'\n", encoding=c.DEFAULT_ENCODING)
        package = ".".join(publisher.relative_to(project).parts)
        with u.Infra.workspace_snapshot(project, (project,)) as snapshot:
            sources = {
                path: entry.text
                for path, entry in u.Infra.workspace_sources(snapshot).items()
            }
            tm.that(
                u.Infra.module_name_for_file(
                    root_module, project_root=project, source_project=snapshot.engine
                ),
                eq=root_module.stem,
            )
            working = {
                **sources,
                target: (
                    f"from {package}.entity import DemoEntity as imported\n"
                    "value = imported\n"
                ),
            }
            for lookup_sources in (working, {target: working[target]}):
                tm.that(
                    u.Infra.import_namespace(
                        project,
                        target,
                        sources=lookup_sources,
                        source_project=snapshot.engine,
                    ),
                    eq=(publisher, f"{package}.consumer"),
                )
                tm.that(
                    u.Infra.import_lazy_exports(
                        project,
                        package,
                        sources=lookup_sources,
                        source_project=snapshot.engine,
                    ),
                    eq={"DemoEntity": f"{package}.entity"},
                )
            tm.that(
                u.Infra.import_namespace(
                    project, unowned, sources=sources, source_project=snapshot.engine
                ),
                eq=None,
            )
            for missing in (namespace, undeclared.name):
                tm.that(
                    u.Infra.import_package_dir(
                        project,
                        missing,
                        sources=sources,
                        source_project=snapshot.engine,
                    ),
                    eq=None,
                )
            tm.fail(
                u.Infra.plan_import_normalization(
                    project,
                    (orphan,),
                    sources=sources,
                    declared_files=(),
                    snapshot=snapshot,
                ),
                has="namespace without an owned package init",
            )
            plans = tm.ok(
                u.Infra.plan_import_normalization(
                    project,
                    (target,),
                    sources=working,
                    declared_files=(),
                    snapshot=snapshot,
                )
            )
            tm.that(plans, length=1)
            desired = tm.not_none(plans[0].desired_content).decode(c.DEFAULT_ENCODING)
            tm.that(
                desired, eq=f"from {package} import DemoEntity\nvalue = DemoEntity\n"
            )
            tm.that(
                tm.ok(
                    u.Infra.plan_import_normalization(
                        project,
                        (target,),
                        sources={**working, target: desired},
                        declared_files=(),
                        snapshot=snapshot,
                    )
                ),
                eq=(),
            )
            # Settings is no layer-zero root (operator decision 2026-11-19):
            # it imports through the lazy package initializer like any module.
            plans = tm.ok(
                u.Infra.plan_import_normalization(
                    project,
                    (settings,),
                    sources={
                        **sources,
                        settings: f"from {package} import DemoEntity\n",
                    },
                    declared_files=(),
                    snapshot=snapshot,
                ),
            )
            tm.that(plans, length=1)
            tm.that(
                tm.not_none(plans[0].desired_content).decode(c.DEFAULT_ENCODING),
                has=f"if TYPE_CHECKING:\n    from {package} import DemoEntity\n",
            )
        tm.that((project / namespace / c.Infra.INIT_PY).exists(), eq=False)
        tm.that(target.read_text(encoding=c.DEFAULT_ENCODING), eq=sources[target])

    @classmethod
    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize(
        ("children", "outcome"),
        [
            (("helpers",), "moves"),
            (("helpers", "support"), "ambiguous"),
            (("_support",), "unchanged"),
        ],
    )
    def test_root_import_of_child_owned_name_moves_to_the_child_package(
        cls, tmp_path: Path, children: tuple[str, ...], outcome: str
    ) -> None:
        """A root import of a child-owned name binds through its one public owner."""
        project, _package = cls._project(tmp_path)
        tests_root = project / c.Infra.DIR_TESTS
        cls._lazy_init(tests_root, {"c": ".constants"})
        (tests_root / "constants.py").write_text(
            "from flext_cli import c\n__all__ = ['c']\n", encoding=c.DEFAULT_ENCODING
        )
        for child in children:
            cls._lazy_init(tests_root / child, {"DemoHelper": ".harness"})
            (tests_root / child / "harness.py").write_text(
                "class DemoHelper:\n    pass\n__all__ = ['DemoHelper']\n",
                encoding=c.DEFAULT_ENCODING,
            )
        source = "from tests import DemoHelper, c\n\nvalue = (DemoHelper, c)\n"
        if outcome == "ambiguous":
            with FlextInfraTestRunner.nodes.raises(
                ValueError, match="Ambiguous declared public import tests.DemoHelper"
            ):
                u.Infra.normalize_import_source(
                    project_root=project,
                    file_path=tests_root / "test_demo.py",
                    source=source,
                )
            return
        normalized = tm.ok(
            u.Infra.normalize_import_source(
                project_root=project,
                file_path=tests_root / "test_demo.py",
                source=source,
            )
        )
        if outcome == "unchanged":
            tm.that(normalized, eq=source)
            return
        tm.that(normalized, has="from tests import c\n")
        tm.that(normalized, has="from tests.helpers import DemoHelper\n")
        tm.that(normalized, lacks="from tests import DemoHelper")
