"""Generic member publication preserves native types and runtime identities.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import sys
from pathlib import Path

from tests import FlextInfraGatesPyrefly, c, m, p, tm, u

pytestmark = c.Tests.MARK.slow


class TestsFacadeGenericPublication:
    """A generic member class preserves its identity through native inheritance."""

    @staticmethod
    def _part(*, generic: bool, additional_generics: bool = True) -> str:
        """Declare one generic (or plain) summary beside a plain entry.

        Returns:
            The part module source.

        """
        summary = (
            "    class Summary[V](m.RootModel[dict[str, V]]):\n"
            if generic
            else "    class Summary(m.RootModel[dict[str, int]]):\n"
        )
        imports = (
            "from collections.abc import Callable\n" if additional_generics else ""
        )
        additional = (
            "    class Bounded[T: int = int]:\n"
            '        """One bounded value with a native default."""\n\n'
            "        def __init__(self, value: T) -> None:\n"
            "            self.value = value\n\n"
            "    class Items[*Values]:\n"
            '        """A native variadic value tuple."""\n\n'
            "        def __init__(self, *values: *Values) -> None:\n"
            "            self.values: tuple[*Values] = values\n\n"
            "    class Callback[**Parameters, Value]:\n"
            '        """A callable retaining its native parameter specification."""\n\n'
            "        def __init__(\n"
            "            self, callback: Callable[Parameters, Value]\n"
            "        ) -> None:\n"
            "            self.callback = callback\n\n"
            "        def __call__(\n"
            "            self, *args: Parameters.args, **kwargs: Parameters.kwargs\n"
            "        ) -> Value:\n"
            "            return self.callback(*args, **kwargs)\n\n\n"
            if additional_generics
            else "\n"
        )
        return (
            f"{imports}"
            "from flext_core import m\n\n\n"
            "class ModelsLedger:\n"
            '    """Ledger records."""\n\n'
            "    class Entry(m.BaseModel):\n"
            '        """One ledger entry."""\n\n'
            "        amount: int = 0\n\n"
            f"{summary}"
            '        """One value per ledger file."""\n\n'
            f"{additional}"
            "__all__: list[str] = ['ModelsLedger']\n"
        )

    @staticmethod
    def _workspace(
        tmp_path: Path, *, additional_generics: bool = True
    ) -> tuple[Path, Path, Path]:
        """Build one package with a model part and its generated facade.

        Returns:
            The repository root, the package directory and the facade path.

        """
        root, package = u.Tests.create_lazy_init_workspace(tmp_path)
        sources = {
            "__init__.py": "",
            "_models/__init__.py": "",
            "_models/ledger.py": TestsFacadeGenericPublication._part(
                generic=True, additional_generics=additional_generics
            ),
            "models.py": "",
            "_protocols/__init__.py": "",
            "_protocols/result.py": (
                "from typing import Protocol, runtime_checkable\n\n\n"
                "class ProtocolsResult:\n"
                '    """Result contracts."""\n\n'
                "    @runtime_checkable\n"
                "    class Result[T](Protocol):\n"
                '        """One typed result value."""\n\n'
                "        @property\n"
                "        def value(self) -> T: ...\n\n\n"
                "__all__: list[str] = ['ProtocolsResult']\n"
            ),
            "protocols.py": (
                f"{c.Infra.AUTOGEN_HEADER}\n"
                '"""Protocol facade."""\n\n'
                "from __future__ import annotations\n\n"
                f"from {package.name}._protocols import ProtocolsResult\n\n\n"
                "class Protocols(ProtocolsResult):\n"
                '    """Public result contracts."""\n\n\n'
                "p = Protocols\n\n__all__: list[str] = ['Protocols', 'p']\n"
            ),
            "cli_protocols.py": (
                f"from {package.name}.protocols import Protocols\n\n\n"
                "class CliProtocols(Protocols):\n"
                '    """First consumer of the generated facade."""\n\n\n'
                "__all__: list[str] = ['CliProtocols']\n"
            ),
            "consumer_protocols.py": (
                f"from {package.name}.cli_protocols import CliProtocols\n\n\n"
                "class ConsumerProtocols(CliProtocols):\n"
                '    """Second consumer of the generated facade."""\n\n\n'
                "__all__: list[str] = ['ConsumerProtocols']\n"
            ),
        }
        for relative, source in sources.items():
            path = package / relative
            tm.ok(u.Cli.ensure_dir(path.parent))
            tm.ok(u.Cli.atomic_write_text_file(path, source))
        tm.ok(u.Tests.materialize_lazy_init(u.Tests.create_lazy_init_service(root)))
        facade = package / "models.py"
        tm.ok(
            u.Cli.atomic_write_text_file(
                facade,
                f"{c.Infra.AUTOGEN_HEADER}\n"
                '"""Model facade."""\n\n'
                "from __future__ import annotations\n\n"
                "from flext_core import FlextModels\n\n"
                f"from {package.name}._models import ModelsLedger\n\n\n"
                "class Models(FlextModels):\n"
                '    """Models."""\n\n'
                "    class Ledger(ModelsLedger):\n"
                '        """Ledger namespace."""\n\n\n'
                "m = Models\n\n"
                "__all__: list[str] = ['Models', 'm']\n",
            )
        )
        return root, package, facade

    @classmethod
    def _rendered(
        cls,
        package: Path,
        facade: Path,
        *,
        family: c.Infra.FacadeFamily = c.Infra.FacadeFamily.M,
        project: p.Infra.RopeProject | None = None,
    ) -> str:
        """Render the facade twice, proving the second render is a no-op.

        A shared ``project`` is refreshed incrementally after the write, so
        the second render reads the published bytes, never the first epoch.

        Returns:
            The rendered facade source.

        """
        rendered = tm.ok(
            tm.not_none(
                u.Infra.render_utility_facade(package, family=family, project=project)
            )
        )
        tm.ok(u.Cli.atomic_write_text_file(facade, rendered))
        if project is not None:
            project.refresh_sources((facade,))
        tm.ok(
            tm.not_none(
                u.Infra.render_utility_facade(package, family=family, project=project)
            ),
            eq=rendered,
        )
        return rendered

    @staticmethod
    def _with_type_only_guard(source: str, guard: str) -> str:
        """Insert an explicit guarded fixture into its declared namespace.

        Returns:
            The source containing the supplied guard and its typing imports.

        """
        future = "from __future__ import annotations\n"
        namespace = '        """Ledger namespace."""\n'
        tm.that(source.count(future), eq=1)
        tm.that(source.count(namespace), eq=1)
        return source.replace(
            future, future + "\nfrom typing import TYPE_CHECKING, TypeAlias\n"
        ).replace(namespace, namespace + "\n" + guard)

    @staticmethod
    def _check_consumer(
        root: Path, consumer: Path, report: Path
    ) -> p.Infra.GateExecution:
        """Read the real static gate's typed result for one consumer.

        Returns:
            The executed Pyrefly gate and its native diagnostics.

        """
        checked = tm.ok(
            u.Cli.run_raw(
                (
                    sys.executable,
                    "-m",
                    "flext_infra",
                    "check",
                    "run",
                    "--repository-root",
                    str(root),
                    "--scope",
                    "self",
                    "--gates",
                    c.Infra.PYREFLY,
                    "--file",
                    consumer.relative_to(root).as_posix(),
                    "--report-output",
                    str(report),
                ),
                cwd=root,
            )
        )
        u.Cli.emit_raw(checked.stdout)
        u.Cli.emit_raw(checked.stderr)
        evidence = m.Infra.CheckReportSummary.model_validate_json(report.read_bytes())
        tm.that(len(evidence.results), eq=1)
        tm.that(tuple(evidence.pending_gates), eq=())
        gate = evidence.results[0].gates[c.Infra.PYREFLY]
        tm.that(
            u.Cli.process_succeeded(checked.outcome),
            eq=gate.result.passed,
            msg=checked.stdout + checked.stderr,
        )
        return gate

    @classmethod
    def test_generic_member_is_published_and_keeps_its_identity(
        cls, tmp_path: Path, native_consumer: p.Tests.NativeConsumer
    ) -> None:
        """Generic members retain their original class without type-only shadows."""
        root, package, facade = cls._workspace(tmp_path)
        rendered = cls._rendered(package, facade)
        tm.that(rendered, lacks="Summary = ModelsLedger.Summary\n")
        tm.that(rendered, lacks="TYPE_CHECKING")
        tm.that(rendered, lacks="TypeAlias")
        tm.that(rendered, lacks="Entry = ModelsLedger.Entry")
        native_consumer(
            f"sys.path.insert(0, {str(package.parent)!r})\n"
            f"from {package.name}.models import m\n"
            f"from {package.name}._models.ledger import ModelsLedger\n"
            "assert m.Ledger.Summary is ModelsLedger.Summary\n"
            "assert 'Summary' not in vars(m.Ledger)\n"
            "assert m.Ledger.Entry is ModelsLedger.Entry\n"
            "assert m.Ledger.Summary[int]({'a.csv': 1}).root == {'a.csv': 1}\n"
            "class Summary(m.Ledger.Summary[int]):\n"
            "    pass\n"
            "assert issubclass(Summary, ModelsLedger.Summary)\n"
            "assert Summary({'a.csv': 2}).root == {'a.csv': 2}\n",
            cwd=root,
        )

    @classmethod
    def test_generated_legacy_guard_retires_in_one_publication(
        cls, tmp_path: Path
    ) -> None:
        """Retire an explicit legacy alias while preserving the native class."""
        _root, package, facade = cls._workspace(tmp_path)
        rendered = cls._rendered(package, facade)
        tm.ok(
            u.Cli.atomic_write_text_file(
                facade,
                cls._with_type_only_guard(
                    rendered,
                    "        if TYPE_CHECKING:\n"
                    "            Summary: TypeAlias = ModelsLedger.Summary\n",
                ),
            )
        )
        migrated = cls._rendered(package, facade)
        tm.that(migrated, eq=rendered)
        tm.that(migrated, lacks="Summary = ModelsLedger.Summary")
        tm.that(migrated, lacks="TypeAlias")

    @classmethod
    def test_authored_type_checking_guard_is_preserved(cls, tmp_path: Path) -> None:
        """A separately authored type alias retains its guard and typing import."""
        _root, package, facade = cls._workspace(tmp_path)
        rendered = cls._rendered(package, facade)
        authored = (
            "        if TYPE_CHECKING:\n            ReviewNote: TypeAlias = str\n"
        )
        tm.ok(
            u.Cli.atomic_write_text_file(
                facade,
                cls._with_type_only_guard(rendered, authored),
            )
        )
        preserved = cls._rendered(package, facade)
        tm.that(preserved, has=authored)
        tm.that(preserved, lacks="Summary = ModelsLedger.Summary")

    @classmethod
    @c.Tests.MARK.parametrize("annotated", [False, True])
    @c.Tests.MARK.parametrize("shadow", [False, True])
    def test_type_only_binding_preserves_a_nonredundant_shadow(
        cls,
        tmp_path: Path,
        native_consumer: p.Tests.NativeConsumer,
        *,
        annotated: bool,
        shadow: bool,
    ) -> None:
        """Only a binding to the effective C3 member may lose its type-only guard."""
        root, package = u.Tests.create_lazy_init_workspace(tmp_path)
        directory = u.Infra.facade_family_declared_by(c.Infra.MODELS_PY).directory
        facade = package / c.Infra.MODELS_PY
        guard = (
            "    if TYPE_CHECKING:\n"
            f"        Entry{': TypeAlias' if annotated else ''} = "
            f"{'LeftPart' if shadow else 'RightPart'}.Entry\n"
        )
        sources = {
            package / c.Infra.INIT_PY: "",
            package / directory / "owners.py": (
                "class RootPart:\n    class Entry:\n        pass\n"
                "class LeftPart(RootPart):\n    pass\n"
                "class RightPart(RootPart):\n    class Entry:\n        pass\n"
                "__all__ = ['RootPart', 'LeftPart', 'RightPart']\n"
            ),
            facade: (
                f"{c.Infra.AUTOGEN_HEADER}\n"
                "from typing import TYPE_CHECKING, TypeAlias\n"
                f"from {package.name}.{directory}.owners import LeftPart, RightPart\n"
                "class Facade(LeftPart, RightPart):\n"
                f"{guard}\n"
                "m = Facade\n__all__ = ['Facade', 'm']\n"
            ),
        }
        for path, source in sources.items():
            tm.ok(u.Cli.ensure_dir(path.parent))
            tm.ok(u.Cli.atomic_write_text_file(path, source))
        service = u.Tests.create_lazy_init_service(root)
        service.module = f"{package.name}.{directory}"
        tm.ok(u.Tests.materialize_lazy_init(service))
        rendered = cls._rendered(package, facade)
        tm.that(guard in rendered, eq=shadow)
        tm.ok(u.Tests.materialize_lazy_init(u.Tests.create_lazy_init_service(root)))
        native_consumer(
            f"sys.path.insert(0, {str(package.parent)!r})\n"
            f"from {package.name}.models import m\n"
            f"from {package.name}.{directory} import RootPart, LeftPart, RightPart\n"
            "assert LeftPart.Entry is RootPart.Entry\n"
            "assert m.Entry is RightPart.Entry\n"
            "assert m.Entry is not LeftPart.Entry\n"
            "assert 'Entry' not in vars(m)\n",
            cwd=root,
        )

    @classmethod
    def test_generic_publication_keeps_native_static_types(
        cls,
        tmp_path: Path,
        native_consumer: p.Tests.NativeConsumer,
        session_runtime: p.Tests.SessionRuntime,
    ) -> None:
        """Preserve concrete result types, constructors and native type parameters."""
        workspace = cls._workspace(tmp_path)
        # One native project serves every render of this invocation; each
        # write is renewed incrementally (ADR-028 Decision 17).
        with u.Infra.facade_source_project(workspace[0]) as (project, _sources):
            cls._prove_native_static_types(
                workspace,
                project=project,
                native_consumer=native_consumer,
                session_runtime=session_runtime,
            )

    @classmethod
    def _prove_native_static_types(
        cls,
        workspace: tuple[Path, Path, Path],
        *,
        project: p.Infra.RopeProject,
        native_consumer: p.Tests.NativeConsumer,
        session_runtime: p.Tests.SessionRuntime,
    ) -> None:
        """Publish, check and re-render the generic facade on one project."""
        root, package, facade = workspace
        rendered = cls._rendered(package, facade, project=project)
        protocols = cls._rendered(
            package,
            package / "protocols.py",
            family=c.Infra.FacadeFamily.P,
            project=project,
        )
        tm.ok(
            u.Tests.create_python_environment(
                root,
                dependency_projects=u.Tests.python_dependency_projects(
                    root, session_runtime=session_runtime
                ),
                session_runtime=session_runtime,
            )
        )
        u.Tests.provision_checkout(root)
        reports = tm.ok(u.Cli.ensure_dir(root / c.Infra.REPORTS_DIR_NAME))
        consumer = package / "consumer.py"
        tm.ok(
            u.Cli.atomic_write_text_file(
                consumer,
                "from typing import assert_type\n"
                "from flext_core import r\n"
                f"from {package.name}.consumer_protocols import "
                "ConsumerProtocols as p\n"
                f"from {package.name}.models import m\n\n\n"
                "def read_value(value: p.Result[int]) -> int:\n"
                '    """Read the concrete result value."""\n'
                "    assert_type(value.value, int)\n"
                "    return value.value\n\n\n"
                "class Summary(m.Ledger.Summary[int]):\n"
                '    """A concrete subclass of the published model."""\n\n\n'
                "summary = Summary({'a.csv': 1})\n"
                "assert_type(summary.root, dict[str, int])\n"
                "bounded: m.Ledger.Bounded = m.Ledger.Bounded(1)\n"
                "assert_type(bounded.value, int)\n"
                "items = m.Ledger.Items[int, str](1, 'a')\n"
                "assert_type(items.values, tuple[int, str])\n"
                "callback = m.Ledger.Callback[[int], str](str)\n"
                "assert_type(callback(1), str)\n"
                "result = r[int].ok(7)\n"
                "assert_type(read_value(result), int)\n",
            )
        )
        project.refresh_sources((consumer,))
        positive = cls._check_consumer(
            root, consumer, reports / "generic-publication-positive.json"
        )
        tm.that(positive.result.passed, eq=True, msg="\n".join(positive.result.errors))
        tm.that(positive.issues, eq=())
        native_consumer(
            f"sys.path.insert(0, {str(package.parent)!r})\n"
            f"from {package.name}.protocols import Protocols\n"
            f"from {package.name}._protocols.result import ProtocolsResult\n"
            f"from {package.name}.consumer_protocols import ConsumerProtocols\n"
            f"from {package.name}.models import m\n"
            f"from {package.name}._models.ledger import ModelsLedger\n"
            f"from {package.name}.consumer import (\n"
            "    Summary, bounded, callback, items, read_value, result, summary,\n"
            ")\n"
            "assert Protocols.Result is ProtocolsResult.Result\n"
            "assert ConsumerProtocols.Result is ProtocolsResult.Result\n"
            "assert 'Result' not in vars(Protocols)\n"
            "assert isinstance(result, ProtocolsResult.Result)\n"
            "assert read_value(result) == 7\n"
            "assert issubclass(Summary, ModelsLedger.Summary)\n"
            "assert summary.root == {'a.csv': 1}\n"
            "assert m.Ledger.Bounded is ModelsLedger.Bounded\n"
            "assert m.Ledger.Items is ModelsLedger.Items\n"
            "assert m.Ledger.Callback is ModelsLedger.Callback\n"
            "assert bounded.value == 1\n"
            "assert items.values == (1, 'a')\n"
            "assert callback(1) == '1'\n",
            cwd=root,
        )
        negative = package / "consumer_bad.py"
        tm.ok(
            u.Cli.atomic_write_text_file(
                negative,
                f"from {package.name}.consumer_protocols import "
                "ConsumerProtocols as p\n\n\n"
                "def wrong_value(value: p.Result[int]) -> str:\n"
                '    """Expose a real precision error to the checker."""\n'
                "    return value.value\n",
            )
        )
        project.refresh_sources((negative,))
        rejected = cls._check_consumer(
            root, negative, reports / "generic-publication-negative.json"
        )
        tm.that(rejected.result.passed, eq=False)
        tm.that(tuple(issue.code for issue in rejected.issues), eq=("bad-return",))
        tm.that(
            all(Path(issue.file).name == negative.name for issue in rejected.issues),
            eq=True,
        )
        tm.that(cls._rendered(package, facade, project=project), eq=rendered)
        tm.that(
            cls._rendered(
                package,
                package / "protocols.py",
                family=c.Infra.FacadeFamily.P,
                project=project,
            ),
            eq=protocols,
        )

    @classmethod
    @c.Tests.MARK.parametrize("additional_generics", [False, True])
    def test_publication_retires_when_the_member_stops_being_generic(
        cls, tmp_path: Path, *, additional_generics: bool
    ) -> None:
        """A member that is no longer generic retires its former guarded alias."""
        _root, package, facade = cls._workspace(
            tmp_path, additional_generics=additional_generics
        )
        rendered = cls._rendered(package, facade)
        tm.ok(
            u.Cli.atomic_write_text_file(
                facade,
                cls._with_type_only_guard(
                    rendered,
                    "        if TYPE_CHECKING:\n"
                    "            Summary = ModelsLedger.Summary\n",
                ),
            )
        )
        tm.ok(
            u.Cli.atomic_write_text_file(
                package / "_models/ledger.py",
                cls._part(generic=False, additional_generics=additional_generics),
            )
        )
        rendered = cls._rendered(package, facade)
        tm.that(rendered, lacks="TypeAlias")
        tm.that(rendered, lacks="Summary = ModelsLedger.Summary")
        if not additional_generics:
            tm.that(rendered, lacks="TYPE_CHECKING")

    @classmethod
    def test_previous_explicit_publication_migrates_once(cls, tmp_path: Path) -> None:
        """Regeneration removes the old guard and its unused typing import."""
        _root, package, facade = cls._workspace(tmp_path, additional_generics=False)
        rendered = cls._rendered(package, facade)
        previous = cls._with_type_only_guard(
            rendered,
            "        if TYPE_CHECKING:\n"
            "            Summary: TypeAlias = ModelsLedger.Summary\n",
        )
        tm.ok(u.Cli.atomic_write_text_file(facade, previous))
        tm.that(cls._rendered(package, facade), eq=rendered)

    @classmethod
    @c.Tests.MARK.parametrize("annotated", [False, True])
    def test_authored_specialization_is_not_a_generated_publication(
        cls, tmp_path: Path, *, annotated: bool
    ) -> None:
        """A specialized authored alias keeps its type arguments and guard."""
        _root, package, facade = cls._workspace(tmp_path, additional_generics=False)
        rendered = cls._rendered(package, facade)
        annotation = ": TypeAlias" if annotated else ""
        specialized = f"Summary{annotation} = ModelsLedger.Summary[int]\n"
        authored = cls._with_type_only_guard(
            rendered, "        if TYPE_CHECKING:\n" + "            " + specialized
        )
        tm.ok(u.Cli.atomic_write_text_file(facade, authored))
        regenerated = cls._rendered(package, facade)
        tm.that(regenerated, has=specialized)
        tm.that(regenerated, lacks="Summary = ModelsLedger.Summary\n")

    @classmethod
    def test_native_checker_preserves_generic_class_contracts(
        cls, tmp_path: Path, native_consumer: p.Tests.NativeConsumer
    ) -> None:
        """Check real constructors, inherited protocols and rejected arguments."""
        root, package, facade = cls._workspace(tmp_path, additional_generics=False)
        part = cls._part(generic=True, additional_generics=False).replace(
            "from flext_core import m\n",
            "from collections.abc import Callable\n"
            "from decimal import Decimal as _Bound\n"
            "from flext_core import m\n",
        )
        part = part.replace(
            "__all__: list[str]",
            "    class Bounded[T: _Bound = _Bound]:\n"
            "        def __init__(self, value: T) -> None:\n"
            "            self.value = value\n\n"
            '    class Forward[T: "_Bound" = _Bound]:\n'
            "        def __init__(self, value: T) -> None:\n"
            "            self.value = value\n\n"
            "    class Choice[T: (str, bytes) = str]:\n"
            "        def __init__(self, value: T) -> None:\n"
            "            self.value = value\n\n"
            "    class ReadOnly[T]:\n"
            "        def __init__(self, value: T) -> None:\n"
            "            self._value = value\n\n"
            "        @property\n"
            "        def value(self) -> T:\n"
            "            return self._value\n\n"
            "    class Callback[R, **P]:\n"
            "        def __init__(self, callback: Callable[P, R]) -> None:\n"
            "            self.callback = callback\n\n"
            "        def __call__(self, *args: P.args, **kwargs: P.kwargs) -> R:\n"
            "            return self.callback(*args, **kwargs)\n\n"
            "    class Bundle[*Ts]:\n"
            "        def __init__(self, *items: *Ts) -> None:\n"
            "            self.items = items\n\n\n"
            "__all__: list[str]",
        )
        tm.ok(u.Cli.atomic_write_text_file(package / "_models/ledger.py", part))
        model_source = (
            tm
            .ok(u.Cli.files_read_text(facade))
            .replace(
                "from flext_core import FlextModels\n",
                "from builtins import bytes as _Bound\n"
                "from flext_core import FlextModels\n",
            )
            .replace(
                '        """Ledger namespace."""\n',
                '        """Ledger namespace."""\n\n'
                "        @staticmethod\n"
                "        def keep_bound(value: _Bound) -> _Bound:\n"
                "            return value\n",
            )
        )
        tm.ok(u.Cli.atomic_write_text_file(facade, model_source))
        protocol_facade = package / "protocols.py"
        for path, source in {
            package / "_protocols/result.py": (
                "from typing import Protocol\n\n"
                "class ProtocolsResult:\n"
                "    class Result[T](Protocol):\n"
                "        @property\n"
                "        def value(self) -> T: ...\n\n"
                "__all__: list[str] = ['ProtocolsResult']\n"
            ),
            protocol_facade: (
                f"{c.Infra.AUTOGEN_HEADER}\n"
                '"""Protocol facade."""\n\n'
                f"from {package.name}._protocols import ProtocolsResult\n\n"
                "class Protocols:\n"
                "    class Ledger(ProtocolsResult):\n"
                '        """Ledger protocols."""\n\n'
                "p = Protocols\n\n"
                "__all__: list[str] = ['Protocols', 'p']\n"
            ),
        }.items():
            tm.ok(u.Cli.atomic_write_text_file(path, source))
        tm.ok(u.Tests.materialize_lazy_init(u.Tests.create_lazy_init_service(root)))
        cls._rendered(package, facade)
        rendered_protocols = tm.ok(
            tm.not_none(u.Infra.render_utility_facade(package, family="p"))
        )
        tm.ok(u.Cli.atomic_write_text_file(protocol_facade, rendered_protocols))
        tm.ok(
            tm.not_none(u.Infra.render_utility_facade(package, family="p")),
            eq=rendered_protocols,
        )
        consumer = package / "consumer.py"
        source = (
            "from decimal import Decimal\n"
            "from typing import assert_type\n"
            f"from {package.name}.models import m\n"
            f"from {package.name}.protocols import p\n\n"
            "class CliProtocols(p):\n    pass\n\n"
            "class ChartsProtocols(CliProtocols):\n    pass\n\n"
            "class IntResult:\n"
            "    @property\n"
            "    def value(self) -> int:\n        return 1\n\n"
            "class TextResult:\n"
            "    @property\n"
            "    def value(self) -> str:\n        return 'one'\n\n"
            "def consume(value: ChartsProtocols.Ledger.Result[int]) -> int:\n"
            "    return value.value\n\n"
            "def default(value: m.Ledger.Bounded) -> Decimal:\n"
            "    return value.value\n\n"
            "def widen(value: m.Ledger.ReadOnly[bool]) -> m.Ledger.ReadOnly[int]:\n"
            "    return value\n\n"
            "def length(value: str) -> int:\n    return len(value)\n\n"
            "assert_type(consume(IntResult()), int)\n"
            "assert_type(m.Ledger.Summary[int]({'one': 1}).root, dict[str, int])\n"
            "assert_type(m.Ledger.Bounded[Decimal](Decimal('1')).value, Decimal)\n"
            "assert_type(default(m.Ledger.Bounded(Decimal('1'))), Decimal)\n"
            "assert_type(m.Ledger.Forward[Decimal](Decimal('1')).value, Decimal)\n"
            "assert_type(m.Ledger.Choice[str]('one').value, str)\n"
            "assert_type(m.Ledger.Choice[bytes](b'one').value, bytes)\n"
            "assert_type(widen(m.Ledger.ReadOnly[bool](True)).value, int)\n"
            "assert_type(m.Ledger.Callback[int, [str]](length)('one'), int)\n"
            "assert_type(m.Ledger.Bundle[int, str](1, 'one').items, tuple[int, str])\n"
            "assert_type(m.Ledger.keep_bound(b'one'), bytes)\n"
        )
        tm.ok(u.Cli.atomic_write_text_file(consumer, source))
        native_consumer(
            f"sys.path.insert(0, {str(package.parent)!r})\n"
            "from decimal import Decimal\n"
            "from typing import get_type_hints\n"
            f"from {package.name}.models import m\n"
            f"from {package.name}._models.ledger import ModelsLedger\n"
            f"from {package.name}._protocols.result import ProtocolsResult\n"
            f"from {package.name}.consumer import ChartsProtocols, consume\n"
            "for name in ('Summary', 'Bounded', 'Forward', 'Choice', 'ReadOnly', "
            "'Callback', 'Bundle'):\n"
            "    projected = getattr(m.Ledger, name)\n"
            "    declared = getattr(ModelsLedger, name)\n"
            "    assert projected is declared\n"
            "    assert projected.__type_params__ is declared.__type_params__\n"
            "    assert name not in vars(m.Ledger)\n"
            "assert m.Ledger.Bounded.__type_params__[0].__bound__ is Decimal\n"
            "assert m.Ledger.Bounded.__type_params__[0].__default__ is Decimal\n"
            "assert ChartsProtocols.Ledger.Result is ProtocolsResult.Result\n"
            "assert get_type_hints(consume)['value'] == ProtocolsResult.Result[int]\n",
            cwd=root,
        )
        pyproject = root / c.PYPROJECT_FILENAME
        tm.ok(
            u.Cli.atomic_write_text_file(
                pyproject,
                tm.ok(u.Cli.files_read_text(pyproject))
                + '\n[tool.pyrefly]\nproject-includes = ["src"]\n',
            )
        )
        u.Tests.provision_checkout(root)
        context = m.Infra.GateContext(
            repository_root=root, reports_dir=root / ".reports"
        )
        context.reports_dir.mkdir(parents=True, exist_ok=True)
        gate = FlextInfraGatesPyrefly(root)
        valid = gate.check(root, context)
        tm.that(valid.result.passed, eq=True, msg=valid.raw_output)
        rejected = (
            "m.Ledger.Bounded[str]('wrong')",
            "m.Ledger.Forward[str]('wrong')",
            "m.Ledger.Choice[int](1)",
            "m.Ledger.Callback[int, [str]](length)(1)",
            "m.Ledger.Bundle[int, str]('wrong', 1)",
            "narrowed: m.Ledger.ReadOnly[bool] = m.Ledger.ReadOnly[int](1)",
            "wrong: ChartsProtocols.Ledger.Result[int] = TextResult()",
        )
        tm.ok(
            u.Cli.atomic_write_text_file(consumer, source + "\n".join(rejected) + "\n")
        )
        invalid = gate.check(root, context)
        tm.fail(invalid.result.passed)
        tm.that(
            all(
                any(
                    issue.file.endswith(consumer.name)
                    and issue.line == len(source.splitlines()) + offset
                    for issue in invalid.issues
                )
                for offset in range(1, len(rejected) + 1)
            ),
            eq=True,
            msg=invalid.raw_output,
        )

    @staticmethod
    def test_real_facade_generic_member_subscripts_and_calls() -> None:
        """The published generic member types and runs through ``m.Infra``."""
        counts = m.Infra.ModScanCounts[m.Infra.ModScanFinding](entries=())
        tm.that(counts.findings, eq=0)
        tm.that(isinstance(counts, p.Infra.ModScanCounts), eq=True)
