"""Generic member publication preserves native types and runtime identities.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import sys
from pathlib import Path

from tests import c, m, p, tm, u

pytestmark = c.Tests.MARK.slow


class TestsFacadeGenericPublication:
    """A generic member class keeps its identity and gains one publication."""

    @staticmethod
    def _part(*, generic: bool) -> str:
        """Declare one generic (or plain) summary beside a plain entry.

        Returns:
            The part module source.

        """
        summary = (
            "    class Summary[V](m.RootModel[dict[str, V]]):\n"
            if generic
            else "    class Summary(m.RootModel[dict[str, int]]):\n"
        )
        return (
            "from collections.abc import Callable\n"
            "from flext_core import m\n\n\n"
            "class ModelsLedger:\n"
            '    """Ledger records."""\n\n'
            "    class Entry(m.BaseModel):\n"
            '        """One ledger entry."""\n\n'
            "        amount: int = 0\n\n"
            f"{summary}"
            '        """One value per ledger file."""\n\n'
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
            "__all__: list[str] = ['ModelsLedger']\n"
        )

    @staticmethod
    def _workspace(tmp_path: Path) -> tuple[Path, Path, Path]:
        """Build one package with a model part and its generated facade.

        Returns:
            The repository root, the package directory and the facade path.

        """
        root, package = u.Tests.create_lazy_init_workspace(tmp_path)
        sources = {
            "__init__.py": "",
            "_models/__init__.py": "",
            "_models/ledger.py": TestsFacadeGenericPublication._part(generic=True),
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
    ) -> str:
        """Render the facade twice, proving the second render is a no-op.

        Returns:
            The rendered facade source.

        """
        rendered = tm.ok(
            tm.not_none(u.Infra.render_utility_facade(package, family=family))
        )
        tm.ok(u.Cli.atomic_write_text_file(facade, rendered))
        tm.ok(
            tm.not_none(u.Infra.render_utility_facade(package, family=family)),
            eq=rendered,
        )
        return rendered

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
        """Only generic members gain a type-only binding to the original class."""
        root, package, facade = cls._workspace(tmp_path)
        rendered = cls._rendered(package, facade)
        tm.that(rendered, has="        Summary = ModelsLedger.Summary\n")
        tm.that(rendered, has="from typing import TYPE_CHECKING\n")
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
        """Replace the old generated alias without retaining duplicate bindings."""
        _root, package, facade = cls._workspace(tmp_path)
        rendered = cls._rendered(package, facade)
        tm.ok(
            u.Cli.atomic_write_text_file(
                facade,
                rendered.replace(
                    "from typing import TYPE_CHECKING\n",
                    "from typing import TYPE_CHECKING, TypeAlias\n",
                ).replace(
                    "Summary = ModelsLedger.Summary",
                    "Summary: TypeAlias = ModelsLedger.Summary",
                ),
            )
        )
        migrated = cls._rendered(package, facade)
        tm.that(migrated, eq=rendered)
        tm.that(migrated.count("Summary = ModelsLedger.Summary"), eq=1)
        tm.that(migrated, lacks="TypeAlias")

    @classmethod
    def test_authored_type_checking_guard_is_preserved(cls, tmp_path: Path) -> None:
        """A separately authored type alias retains its guard and typing import."""
        _root, package, facade = cls._workspace(tmp_path)
        rendered = cls._rendered(package, facade)
        authored = (
            "        if TYPE_CHECKING:\n"
            "            ReviewNote: TypeAlias = str\n"
        )
        tm.ok(
            u.Cli.atomic_write_text_file(
                facade,
                rendered.replace(
                    "from typing import TYPE_CHECKING\n",
                    "from typing import TYPE_CHECKING, TypeAlias\n",
                ).replace(
                    "        if TYPE_CHECKING:\n",
                    authored + "\n        if TYPE_CHECKING:\n",
                    1,
                ),
            )
        )
        preserved = cls._rendered(package, facade)
        tm.that(preserved, has=authored)
        tm.that(preserved.count("Summary = ModelsLedger.Summary"), eq=1)

    @classmethod
    @c.Tests.MARK.parametrize("shadow", [False, True])
    def test_type_only_binding_preserves_a_nonredundant_shadow(
        cls,
        tmp_path: Path,
        native_consumer: p.Tests.NativeConsumer,
        *,
        shadow: bool,
    ) -> None:
        """Only a binding to the effective C3 member may lose its type-only guard."""
        root, package = u.Tests.create_lazy_init_workspace(tmp_path)
        directory = u.Infra.facade_family_declared_by(c.Infra.MODELS_PY).directory
        facade = package / c.Infra.MODELS_PY
        owner = "LeftPart" if shadow else "RightPart"
        guard = f"    if TYPE_CHECKING:\n        Entry = {owner}.Entry\n"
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
                "from typing import TYPE_CHECKING\n"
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
        root, package, facade = cls._workspace(tmp_path)
        rendered = cls._rendered(package, facade)
        protocols = cls._rendered(
            package,
            package / "protocols.py",
            family=c.Infra.FacadeFamily.P,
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
        rejected = cls._check_consumer(
            root, negative, reports / "generic-publication-negative.json"
        )
        tm.that(rejected.result.passed, eq=False)
        tm.that(tuple(issue.code for issue in rejected.issues), eq=("bad-return",))
        tm.that(
            all(Path(issue.file).name == negative.name for issue in rejected.issues),
            eq=True,
        )
        tm.that(cls._rendered(package, facade), eq=rendered)
        tm.that(
            cls._rendered(
                package, package / "protocols.py", family=c.Infra.FacadeFamily.P
            ),
            eq=protocols,
        )

    @classmethod
    def test_publication_retires_when_the_member_stops_being_generic(
        cls, tmp_path: Path
    ) -> None:
        """A member that is no longer generic returns to pure MRO composition."""
        _root, package, facade = cls._workspace(tmp_path)
        cls._rendered(package, facade)
        tm.ok(
            u.Cli.atomic_write_text_file(
                package / "_models/ledger.py", cls._part(generic=False)
            )
        )
        rendered = cls._rendered(package, facade)
        tm.that(rendered, lacks="TypeAlias")
        tm.that(rendered, lacks="Summary = ModelsLedger.Summary")

    @staticmethod
    def test_real_facade_generic_member_subscripts_and_calls() -> None:
        """The published generic member types and runs through ``m.Infra``."""
        counts = m.Infra.ModScanCounts[m.Infra.ModScanFinding](entries=())
        tm.that(counts.findings, eq=0)
        tm.that(isinstance(counts, p.Infra.ModScanCounts), eq=True)
