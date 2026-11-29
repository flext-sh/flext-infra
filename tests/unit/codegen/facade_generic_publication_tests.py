"""Generic member classes are published so mypy can subscript them.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from pathlib import Path

from tests import FlextInfraGatesPyrefly, c, m, p, tm, u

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
            "from flext_core import m\n\n\n"
            "class ModelsLedger:\n"
            '    """Ledger records."""\n\n'
            "    class Entry(m.BaseModel):\n"
            '        """One ledger entry."""\n\n'
            "        amount: int = 0\n\n"
            f"{summary}"
            '        """One value per ledger file."""\n\n\n'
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
            "protocols.py": (
                "class Protocols:\n    pass\n\n\n"
                "p = Protocols\n\n__all__: list[str] = ['Protocols', 'p']\n"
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
    def _rendered(cls, package: Path, facade: Path) -> str:
        """Render the facade twice, proving the second render is a no-op.

        Returns:
            The rendered facade source.

        """
        rendered = tm.ok(
            tm.not_none(u.Infra.render_utility_facade(package, family="m"))
        )
        tm.ok(u.Cli.atomic_write_text_file(facade, rendered))
        tm.ok(
            tm.not_none(u.Infra.render_utility_facade(package, family="m")),
            eq=rendered,
        )
        return rendered

    @classmethod
    def test_generic_member_is_published_and_keeps_its_identity(
        cls, tmp_path: Path, native_consumer: p.Tests.NativeConsumer
    ) -> None:
        """Only the generic member gains a type-only direct class alias."""
        root, package, facade = cls._workspace(tmp_path)
        rendered = cls._rendered(package, facade)
        tm.that(rendered, has="        Summary = ModelsLedger.Summary\n")
        tm.that(rendered, has="from typing import TYPE_CHECKING\n")
        tm.that(rendered, lacks="TypeAlias")
        tm.that(rendered, lacks="Entry =")
        native_consumer(
            f"sys.path.insert(0, {str(package.parent)!r})\n"
            f"from {package.name}.models import m\n"
            f"from {package.name}._models.ledger import ModelsLedger\n"
            "assert m.Ledger.Summary is ModelsLedger.Summary\n"
            "assert 'Summary' not in vars(m.Ledger)\n"
            "assert m.Ledger.Entry is ModelsLedger.Entry\n"
            "assert m.Ledger.Summary[int]({'a.csv': 1}).root == {'a.csv': 1}\n",
            cwd=root,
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
        tm.that(rendered, lacks="Summary =")
        tm.that(rendered, lacks="TYPE_CHECKING")

    @classmethod
    def test_previous_explicit_publication_migrates_once(cls, tmp_path: Path) -> None:
        """Regeneration replaces the old guard and removes its unused import."""
        _root, package, facade = cls._workspace(tmp_path)
        rendered = cls._rendered(package, facade)
        previous = rendered.replace(
            "from typing import TYPE_CHECKING\n",
            "from typing import TYPE_CHECKING, TypeAlias\n",
        ).replace(
            "Summary = ModelsLedger.Summary\n",
            "Summary: TypeAlias = ModelsLedger.Summary\n",
        )
        tm.ok(u.Cli.atomic_write_text_file(facade, previous))
        tm.that(cls._rendered(package, facade), eq=rendered)

    @classmethod
    @c.Tests.MARK.parametrize("annotated", [False, True])
    def test_authored_specialization_is_not_a_generated_publication(
        cls, tmp_path: Path, *, annotated: bool
    ) -> None:
        """A specialized authored alias keeps its type arguments and guard."""
        _root, package, facade = cls._workspace(tmp_path)
        rendered = cls._rendered(package, facade)
        annotation = ": TypeAlias" if annotated else ""
        specialized = f"Summary{annotation} = ModelsLedger.Summary[int]\n"
        authored = rendered.replace("Summary = ModelsLedger.Summary\n", specialized)
        if annotated:
            authored = authored.replace(
                "from typing import TYPE_CHECKING\n",
                "from typing import TYPE_CHECKING, TypeAlias\n",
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
        root, package, facade = cls._workspace(tmp_path)
        part = cls._part(generic=True).replace(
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
        model_source = tm.ok(u.Cli.files_read_text(facade)).replace(
            "from flext_core import FlextModels\n",
            "from builtins import bytes as _Bound\n"
            "from flext_core import FlextModels\n",
        ).replace(
            '        """Ledger namespace."""\n',
            '        """Ledger namespace."""\n\n'
            "        @staticmethod\n"
            "        def keep_bound(value: _Bound) -> _Bound:\n"
            "            return value\n",
        )
        tm.ok(u.Cli.atomic_write_text_file(facade, model_source))
        protocol_facade = package / "protocols.py"
        sources = {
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
        }
        for path, source in sources.items():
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
