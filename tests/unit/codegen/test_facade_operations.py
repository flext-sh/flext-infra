"""A utility subfacade opens a private part only when an operation is called.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from tests import (
    FlextInfraCodemodLoopPhaseFacadeComponents,
    FlextInfraRopeWorkspace,
    FlextInfraTestRunner,
    c,
    e,
    tm,
    u,
)

if TYPE_CHECKING:
    from pathlib import Path

    from tests import p


pytestmark = FlextInfraTestRunner.nodes.mark.slow

_FACADE = (
    '"""Sheet boundary."""\n\n'
    "from __future__ import annotations\n\n\n"
    "class FlextSampleUtilitiesSheet:\n"
    '    """Sheet operations."""\n\n\n'
    '__all__: list[str] = ["FlextSampleUtilitiesSheet"]\n'
)
_COUNTER = (
    '"""Counter part."""\n\n'
    "from __future__ import annotations\n\n"
    "from collections.abc import Iterator\n"
    "from contextlib import contextmanager\n"
    "from typing import overload\n\n\n"
    "class FlextSampleUtilitiesSheetCounter:\n"
    '    """Count sheets."""\n\n'
    "    _total = 0\n\n"
    "    @classmethod\n"
    "    def sheet_count(cls, step: int = 1, *more: int, **named: int) -> int:\n"
    '        """Count on the part itself.\n\n'
    "        Returns:\n"
    "            The new total.\n\n"
    '        """\n'
    "        cls._total += step + sum(more) + sum(named.values())\n"
    "        return cls._total\n\n"
    "    @staticmethod\n"
    "    @contextmanager\n"
    "    def sheet_open(name: str) -> Iterator[str]:\n"
    '        """Open one sheet.\n\n'
    "        Yields:\n"
    "            Its name.\n\n"
    '        """\n'
    "        yield name\n\n"
    "    @staticmethod\n"
    "    @overload\n"
    "    def sheet_cell(name: str) -> str: ...\n\n"
    "    @staticmethod\n"
    "    @overload\n"
    "    def sheet_cell(name: int) -> int: ...\n\n"
    "    @staticmethod\n"
    "    def sheet_cell(name: str | int) -> str | int:\n"
    '        """Return the cell."""\n'
    "        return name\n\n\n"
    '__all__: list[str] = ["FlextSampleUtilitiesSheetCounter"]\n'
)
_WRITER = (
    '"""Writer part."""\n\n'
    "from __future__ import annotations\n\n"
    "import decimal\n\n\n"
    "class FlextSampleUtilitiesSheetWriter:\n"
    '    """Write sheets."""\n\n'
    "    @staticmethod\n"
    "    def sheet_write(name: str) -> str:\n"
    '        """Write one sheet."""\n'
    "        return str(decimal.Decimal(name))\n\n\n"
    '__all__: list[str] = ["FlextSampleUtilitiesSheetWriter"]\n'
)
# A part that expects the class composing it to supply one member.
_READER_PART = (
    '"""Writer part."""\n\n'
    "from __future__ import annotations\n\n"
    "from typing import TYPE_CHECKING\n\n\n"
    "class FlextSampleUtilitiesSheetWriter:\n"
    '    """Write sheets."""\n\n'
    "    if TYPE_CHECKING:\n\n"
    "        @staticmethod\n"
    "        def _sheet_text(name: str) -> str: ...\n\n"
    "    @classmethod\n"
    "    def sheet_write(cls, name: str) -> str:\n"
    '        """Write one sheet."""\n'
    "        return {}\n\n\n"
    '__all__: list[str] = ["FlextSampleUtilitiesSheetWriter"]\n'
)
# The same part with a text of its own, which an heir could override.
_OWN_READER = (
    _READER_PART
    .format("cls._sheet_text(name)")
    .replace("    if TYPE_CHECKING:\n\n        @", "    @")
    .replace(
        "        def _sheet_text(name: str) -> str: ...\n",
        "    def _sheet_text(name: str) -> str:\n"
        '        """Return the text."""\n'
        "        return name\n",
    )
    .replace("from typing import TYPE_CHECKING\n\n\n", "\n")
)
_HEIR = (
    '"""Heir."""\n\n'
    "from __future__ import annotations\n\n"
    "from flext_sample._utilities.sheet import FlextSampleUtilitiesSheet\n\n\n"
    "class FlextSampleHeir(FlextSampleUtilitiesSheet):\n"
    '    """Change the text."""\n\n'
    "    @staticmethod\n"
    "    def _sheet_text(name: str) -> str:\n"
    '        """Return another text."""\n'
    '        return f"heir {name}"\n'
)
_ROOT = (
    '"""Utility facade."""\n\n'
    "from __future__ import annotations\n\n"
    "from flext_sample._utilities import FlextSampleUtilitiesSheet\n\n\n"
    "class FlextSampleUtilities(FlextSampleUtilitiesSheet):\n"
    '    """Compose every domain."""\n\n\n'
    '__all__: list[str] = ["FlextSampleUtilities"]\n'
)


class TestsFlextInfraFacadeOperations:
    """The generated subfacade keeps the contract of its parts and their cost."""

    @staticmethod
    def _workspace(tmp_path: Path, **sources: str) -> tuple[Path, Path]:
        """Create one package with a ``_sheet`` domain.

        Returns:
            The repository root and its utility family directory.

        """
        root, package = u.Tests.create_lazy_init_workspace(
            tmp_path, project_name="flext-sample", package_name="flext_sample"
        )
        family = package / "_utilities"
        (family / "_sheet").mkdir(parents=True)
        (family / c.Infra.INIT_PY).write_text(
            '"""Utility family."""\n', encoding=c.DEFAULT_ENCODING
        )
        (family / "_sheet" / c.Infra.INIT_PY).write_text(
            '"""Sheet parts."""\n', encoding=c.DEFAULT_ENCODING
        )
        (family / "sheet.py").write_text(_FACADE, encoding=c.DEFAULT_ENCODING)
        (package / "utilities.py").write_text(_ROOT, encoding=c.DEFAULT_ENCODING)
        for stem, source in {
            "counter": _COUNTER,
            "writer": _WRITER,
            **sources,
        }.items():
            (family / "_sheet" / f"{stem}.py").write_text(
                source, encoding=c.DEFAULT_ENCODING
            )
        return root, family

    def test_a_call_opens_only_the_part_it_names(
        self, tmp_path: Path, native_consumer: p.Tests.NativeConsumer
    ) -> None:
        """Opening the facade loads no part, and each call answers as its part."""
        root, family = self._workspace(tmp_path)
        with FlextInfraRopeWorkspace.open_workspace(root) as rope:
            tm.ok(FlextInfraCodemodLoopPhaseFacadeComponents.apply(root, rope))
        native_consumer(
            f"sys.path.insert(0, {str(family.parent.parent)!r})\n"
            "from flext_sample.utilities import FlextSampleUtilities as U\n"
            "domain = 'flext_sample._utilities._sheet'\n"
            "def opened():\n"
            "    return {n for n in sys.modules if n.startswith(domain)}\n"
            "assert opened() == set()\n"
            "assert U.sheet_write('1') == '1'\n"
            "assert opened() == {domain, domain + '.writer'}\n"
            "assert (U.sheet_count(), U.sheet_count(1, 2, x=3)) == (1, 7)\n"
            "from flext_sample._utilities._sheet import (\n"
            "    FlextSampleUtilitiesSheetCounter as Counter,\n"
            ")\n"
            "assert Counter.sheet_count() == 8\n"
            "with U.sheet_open('a') as name:\n"
            "    assert name == 'a'\n"
            "assert (U.sheet_cell('a'), U.sheet_cell(2)) == ('a', 2)\n"
            "assert U.sheet_write.__doc__.startswith('Write one sheet.')\n",
            cwd=root,
        )

    @staticmethod
    def _inheriting(source: str, stem: str) -> str:
        """Inherit one more part, as an author publishes it.

        Returns:
            The source of the subfacade.

        """
        part = f"FlextSampleUtilitiesSheet{stem.title()}"
        head, _class, tail = source.partition("class FlextSampleUtilitiesSheet")
        bases = f"({part}, " if tail.startswith("(") else f"({part}):"
        return (
            head.replace(
                "import annotations\n",
                "import annotations\n\n"
                f"from flext_sample._utilities._sheet.{stem} import {part}\n",
            )
            + f"class FlextSampleUtilitiesSheet{bases}{tail[1:]}"
        )

    def test_a_part_that_the_subfacade_never_offered_stays_internal(
        self, tmp_path: Path, native_consumer: p.Tests.NativeConsumer
    ) -> None:
        """Neither the conversion nor a later run publishes one more name."""
        root, family = self._workspace(tmp_path)
        (family / "sheet.py").write_text(
            self._inheriting(_FACADE, "counter"), encoding=c.DEFAULT_ENCODING
        )
        for _run in range(2):
            with FlextInfraRopeWorkspace.open_workspace(root) as rope:
                tm.ok(FlextInfraCodemodLoopPhaseFacadeComponents.apply(root, rope))
        native_consumer(
            f"sys.path.insert(0, {str(family.parent.parent)!r})\n"
            "from flext_sample.utilities import FlextSampleUtilities as U\n"
            "assert {n for n in dir(U) if n.startswith('sheet_')} == {\n"
            "    'sheet_cell', 'sheet_count', 'sheet_open'\n"
            "}\n",
            cwd=root,
        )

    def test_an_author_publishes_one_more_part_by_inheriting_it(
        self, tmp_path: Path
    ) -> None:
        """The next run converts it beside the calls of the others."""
        root, family = self._workspace(tmp_path)
        facade = family / "sheet.py"
        source = _FACADE
        for stem in ("counter", "writer"):
            tm.that(source, lacks=f"import FlextSampleUtilitiesSheet{stem.title()}")
            facade.write_text(
                self._inheriting(source, stem), encoding=c.DEFAULT_ENCODING
            )
            with FlextInfraRopeWorkspace.open_workspace(root) as rope:
                tm.ok(FlextInfraCodemodLoopPhaseFacadeComponents.apply(root, rope))
            source = facade.read_text(encoding=c.DEFAULT_ENCODING)
        tm.that(source, has=["part.sheet_count(", "part.sheet_write("])

    def test_an_operation_moved_to_an_internal_part_is_refused(
        self, tmp_path: Path
    ) -> None:
        """A published name never leaves the subfacade without a word."""
        root, family = self._workspace(tmp_path)
        facade = family / "sheet.py"
        facade.write_text(
            self._inheriting(self._inheriting(_FACADE, "counter"), "writer"),
            encoding=c.DEFAULT_ENCODING,
        )
        with FlextInfraRopeWorkspace.open_workspace(root) as rope:
            tm.ok(FlextInfraCodemodLoopPhaseFacadeComponents.apply(root, rope))
        published = facade.read_text(encoding=c.DEFAULT_ENCODING)
        (family / "_sheet" / "inner.py").write_text(
            _WRITER.replace("SheetWriter", "SheetInner"), encoding=c.DEFAULT_ENCODING
        )
        (family / "_sheet" / "writer.py").write_text(
            _WRITER.replace("sheet_write", "sheet_erase"), encoding=c.DEFAULT_ENCODING
        )
        with (
            FlextInfraRopeWorkspace.open_workspace(root) as rope,
            FlextInfraTestRunner.nodes.raises(
                e.OperationError,
                match=r"sheet\.py:\d+ sheet_write: moved to \w+SheetInner",
            ),
        ):
            FlextInfraCodemodLoopPhaseFacadeComponents.apply(root, rope)
        tm.that(facade.read_text(encoding=c.DEFAULT_ENCODING), eq=published)

    @FlextInfraTestRunner.nodes.mark.parametrize(
        ("outer", "inner", "part", "reason"),
        [
            (
                "from flext_sample._utilities._sheet import PART\n\n",
                "",
                "PART",
                r"sheet\.py:5 PART: opened with the subfacade",
            ),
            (
                "from flext_sample._utilities import _sheet\n\n",
                "",
                "_sheet.PART",
                r"sheet\.py:5 _sheet: read as a module object",
            ),
            (
                "try:\n"
                "    from flext_sample._utilities._sheet import PART\n"
                "except ImportError:\n    raise\n\n",
                "",
                "PART",
                r"sheet\.py:6 PART: opened with the subfacade",
            ),
            (
                "class _Parts:\n"
                "    from flext_sample._utilities._sheet import PART\n\n\n",
                "",
                "_Parts.PART",
                r"sheet\.py:6 PART: opened with the subfacade",
            ),
            (
                "",
                "from flext_sample._utilities import _sheet\n\n        ",
                "_sheet.PART",
                r"sheet\.py:12 _sheet: read as a module object",
            ),
            (
                "",
                "from flext_sample._utilities._sheet import PART\n\n        ",
                "PART",
                "",
            ),
        ],
        ids=[
            "part-on-top",
            "folder-on-top",
            "part-in-try",
            "part-in-class",
            "folder-inside",
            "part-inside",
        ],
    )
    def test_an_authored_operation_opens_its_part_only_when_called(
        self, tmp_path: Path, outer: str, inner: str, part: str, reason: str
    ) -> None:
        """The refusal names the import and leaves the other domains to convert."""
        root, family = self._workspace(tmp_path)
        name = "FlextSampleUtilitiesSheetWriter"
        facade = family / "sheet.py"
        source = _FACADE.replace(
            "annotations\n\n\n", f"annotations\n\n{outer or chr(10)}"
        ).replace(
            '    """Sheet operations."""\n',
            '    """Sheet operations."""\n\n'
            "    @staticmethod\n"
            "    def sheet_text(name: str) -> str:\n"
            '        """Write one sheet."""\n'
            f"        {inner}return {part}.sheet_write(name)\n",
        )
        source = source.replace("PART", name)
        facade.write_text(source, encoding=c.DEFAULT_ENCODING)
        (family / "_paper").mkdir()
        (family / "_paper" / c.Infra.INIT_PY).write_text(
            '"""Paper parts."""\n', encoding=c.DEFAULT_ENCODING
        )
        (family / "_paper" / "folder.py").write_text(
            _WRITER.replace("SheetWriter", "PaperFolder").replace(
                "sheet_write", "paper_fold"
            ),
            encoding=c.DEFAULT_ENCODING,
        )
        (family / "paper.py").write_text(
            _FACADE.replace("Sheet", "Paper"), encoding=c.DEFAULT_ENCODING
        )
        with FlextInfraRopeWorkspace.open_workspace(root) as rope:
            tm.ok(FlextInfraCodemodLoopPhaseFacadeComponents.apply(root, rope))
        with FlextInfraRopeWorkspace.open_workspace(root) as rope:
            again = FlextInfraCodemodLoopPhaseFacadeComponents.apply(root, rope)
        if reason:
            tm.fail(again, match=reason.replace("PART", name))
        else:
            tm.that(tm.ok(again), eq=False)
        tm.that(facade.read_text(encoding=c.DEFAULT_ENCODING), has="def sheet_text(")
        tm.that(
            (family / "paper.py").read_text(encoding=c.DEFAULT_ENCODING),
            has="part.paper_fold(",
        )

    @FlextInfraTestRunner.nodes.mark.parametrize(
        "authored",
        [
            "    @staticmethod\n"
            "    def sheet_text(name: str) -> str:\n"
            '        """Return the text."""\n'
            "        return name\n",
            "    sheet_limit = 3\n",
        ],
        ids=["operation", "attribute"],
    )
    def test_only_a_wholly_generated_subfacade_carries_the_header(
        self, tmp_path: Path, authored: str
    ) -> None:
        """An authored member removes the header, and its removal restores it."""
        root, family = self._workspace(tmp_path)
        facade = family / "sheet.py"

        def settled() -> str:
            with FlextInfraRopeWorkspace.open_workspace(root) as rope:
                tm.ok(FlextInfraCodemodLoopPhaseFacadeComponents.apply(root, rope))
            return facade.read_text(encoding=c.DEFAULT_ENCODING)

        generated = settled()
        tm.that(generated.startswith(f"{c.Infra.AUTOGEN_HEADER}\n"), eq=True)
        summary = '    """Sheet operations."""\n'
        tm.that(generated, has=summary)
        facade.write_text(
            generated.replace(summary, f"{summary}\n{authored}"),
            encoding=c.DEFAULT_ENCODING,
        )
        kept = settled()
        tm.that(kept, has=authored, lacks=c.Infra.AUTOGEN_MARKER)
        facade.write_text(
            kept.replace(f"\n{authored}", ""), encoding=c.DEFAULT_ENCODING
        )
        tm.that(settled(), eq=generated)

    def test_a_class_beside_the_calls_never_inherits_a_part(
        self, tmp_path: Path
    ) -> None:
        """The import that a converted subfacade would keep on top is refused."""
        root, family = self._workspace(tmp_path)
        facade = family / "sheet.py"
        source = self._inheriting(_FACADE, "writer").replace(
            "\n\n\n__all__",
            "\n\n\nclass FlextSampleUtilitiesOld(FlextSampleUtilitiesSheetWriter):\n"
            '    """The former name."""\n\n\n__all__',
        )
        facade.write_text(source, encoding=c.DEFAULT_ENCODING)
        with FlextInfraRopeWorkspace.open_workspace(root) as rope:
            tm.ok(FlextInfraCodemodLoopPhaseFacadeComponents.apply(root, rope))
        with FlextInfraRopeWorkspace.open_workspace(root) as rope:
            tm.fail(
                FlextInfraCodemodLoopPhaseFacadeComponents.apply(root, rope),
                match=r"sheet\.py:5 \w+SheetWriter: opened with the subfacade",
            )
        tm.that(facade.read_text(encoding=c.DEFAULT_ENCODING), eq=source)

    def test_a_second_run_writes_nothing(self, tmp_path: Path) -> None:
        """The projection reads its own output as settled."""
        root, _family = self._workspace(tmp_path)
        with FlextInfraRopeWorkspace.open_workspace(root) as rope:
            tm.ok(FlextInfraCodemodLoopPhaseFacadeComponents.apply(root, rope))
        settled = {path: path.read_bytes() for path in root.rglob("*.py")}
        with FlextInfraRopeWorkspace.open_workspace(root) as rope:
            tm.that(
                tm.ok(FlextInfraCodemodLoopPhaseFacadeComponents.apply(root, rope)),
                eq=False,
            )
        tm.that({path: path.read_bytes() for path in root.rglob("*.py")}, eq=settled)

    @FlextInfraTestRunner.nodes.mark.parametrize(
        "summary",
        [
            "Returned text of one sheet.",
            "Return the text of one sheet.",
            r"Match \d in one sheet.",
        ],
        ids=["returned", "return", "backslash"],
    )
    def test_a_call_repeats_the_summary_of_its_part(
        self,
        tmp_path: Path,
        native_consumer: p.Tests.NativeConsumer,
        summary: str,
    ) -> None:
        """The summary reads the same, and the documentation law accepts it."""
        documented = _WRITER.replace(
            '"""Write one sheet."""',
            f'r"""{summary}\n\n        Returns:\n            Text.\n\n        """',
        )
        root, family = self._workspace(tmp_path, writer=documented)
        with FlextInfraRopeWorkspace.open_workspace(root) as rope:
            tm.ok(FlextInfraCodemodLoopPhaseFacadeComponents.apply(root, rope))
        native_consumer(
            f"sys.path.insert(0, {str(family.parent.parent)!r})\n"
            "from flext_sample.utilities import FlextSampleUtilities as U\n"
            "text = U.sheet_write.__doc__\n"
            f"assert text.partition('\\n')[0] == {summary!r}\n"
            f"assert ('Returns:' in text) is {not summary.startswith('Return ')}\n",
            cwd=root,
        )

    @FlextInfraTestRunner.nodes.mark.parametrize(
        ("written", "edited"),
        [
            ("part.sheet_write(name)", "part.sheet_write(name).strip()"),
            ("part.sheet_count(step", "1 + part.sheet_count(step"),
        ],
        ids=["only-method", "beside-others"],
    )
    def test_an_edited_call_is_refused(
        self, tmp_path: Path, written: str, edited: str
    ) -> None:
        """The generator never drops what an author wrote among its calls."""
        root, family = self._workspace(tmp_path)
        with FlextInfraRopeWorkspace.open_workspace(root) as rope:
            tm.ok(FlextInfraCodemodLoopPhaseFacadeComponents.apply(root, rope))
        facade = family / "sheet.py"
        source = facade.read_text(encoding=c.DEFAULT_ENCODING)
        tm.that(source, has=written)
        source = source.replace(written, edited)
        facade.write_text(source, encoding=c.DEFAULT_ENCODING)
        with (
            FlextInfraRopeWorkspace.open_workspace(root) as rope,
            FlextInfraTestRunner.nodes.raises(
                e.OperationError, match="authored among generated calls"
            ),
        ):
            FlextInfraCodemodLoopPhaseFacadeComponents.apply(root, rope)
        tm.that(facade.read_text(encoding=c.DEFAULT_ENCODING), eq=source)

    @FlextInfraTestRunner.nodes.mark.parametrize(
        "bound",
        [
            'digits = "sheet"',
            "from string import octdigits as digits\n\nLIMIT = digits",
        ],
    )
    def test_a_default_never_reads_another_object_of_the_subfacade(
        self, tmp_path: Path, bound: str
    ) -> None:
        """The refusal stands at the line of the subfacade that binds the name."""
        root, family = self._workspace(
            tmp_path,
            writer=_WRITER.replace(
                "import decimal\n", "import decimal\nfrom string import digits\n"
            ).replace("(name: str)", "(name: str = digits)"),
        )
        (family / "sheet.py").write_text(
            _FACADE.replace("\n\n\nclass", f"\n\n{bound}\n\n\nclass"),
            encoding=c.DEFAULT_ENCODING,
        )
        with FlextInfraRopeWorkspace.open_workspace(root) as rope:
            tm.ok(FlextInfraCodemodLoopPhaseFacadeComponents.apply(root, rope))
        source = (family / "sheet.py").read_text(encoding=c.DEFAULT_ENCODING)
        line = source.partition(bound.partition("\n")[0])[0].count("\n") + 1
        with FlextInfraRopeWorkspace.open_workspace(root) as rope:
            tm.fail(
                FlextInfraCodemodLoopPhaseFacadeComponents.apply(root, rope),
                match=rf"sheet\.py:{line} sheet_write: .* binds another digits",
            )

    def test_a_decorator_stays_on_the_subfacade(
        self, tmp_path: Path, native_consumer: p.Tests.NativeConsumer
    ) -> None:
        """A final subfacade still inherits its own calls."""
        root, family = self._workspace(tmp_path)
        (family / "sheet.py").write_text(
            _FACADE.replace(
                "\n\n\nclass", "\n\nfrom typing import final\n\n\n@final\nclass"
            ),
            encoding=c.DEFAULT_ENCODING,
        )
        for _run in range(2):
            with FlextInfraRopeWorkspace.open_workspace(root) as rope:
                tm.ok(FlextInfraCodemodLoopPhaseFacadeComponents.apply(root, rope))
        native_consumer(
            f"sys.path.insert(0, {str(family.parent.parent)!r})\n"
            "from flext_sample._utilities.sheet import FlextSampleUtilitiesSheet as S\n"
            "assert S.__final__\n"
            "assert not any(hasattr(base, '__final__') for base in S.__bases__)\n"
            "assert S.sheet_write('1') == '1'\n",
            cwd=root,
        )

    def test_a_default_binds_at_runtime_what_an_annotation_only_named(
        self, tmp_path: Path, native_consumer: p.Tests.NativeConsumer
    ) -> None:
        """A changed part signature reaches a subfacade rendered before it."""
        typed = _WRITER.replace("(name: str)", "(name: decimal.Decimal | None = None)")
        root, family = self._workspace(tmp_path, writer=typed)
        with FlextInfraRopeWorkspace.open_workspace(root) as rope:
            tm.ok(FlextInfraCodemodLoopPhaseFacadeComponents.apply(root, rope))
        tm.that(
            (family / "sheet.py").read_text(encoding=c.DEFAULT_ENCODING),
            has="    import decimal\n",
        )
        (family / "_sheet" / "writer.py").write_text(
            typed.replace("Decimal | None = None", "Decimal = decimal.Decimal(3)"),
            encoding=c.DEFAULT_ENCODING,
        )
        with FlextInfraRopeWorkspace.open_workspace(root) as rope:
            tm.ok(FlextInfraCodemodLoopPhaseFacadeComponents.apply(root, rope))
        native_consumer(
            f"sys.path.insert(0, {str(family.parent.parent)!r})\n"
            "from flext_sample.utilities import FlextSampleUtilities as U\n"
            "assert U.sheet_write() == '3'\n",
            cwd=root,
        )

    def test_a_positional_only_receiver_takes_its_marker_along(
        self, tmp_path: Path, native_consumer: p.Tests.NativeConsumer
    ) -> None:
        """A caller never passes the receiver, so neither does the call."""
        root, family = self._workspace(
            tmp_path,
            writer=_WRITER.replace("@staticmethod", "@classmethod").replace(
                "(name: str)", "(cls, /, name: str)"
            ),
        )
        with FlextInfraRopeWorkspace.open_workspace(root) as rope:
            tm.ok(FlextInfraCodemodLoopPhaseFacadeComponents.apply(root, rope))
        native_consumer(
            f"sys.path.insert(0, {str(family.parent.parent)!r})\n"
            "from flext_sample.utilities import FlextSampleUtilities as U\n"
            "assert U.sheet_write(name='4') == '4'\n",
            cwd=root,
        )

    def test_an_heir_that_overrides_a_read_member_is_refused(
        self, tmp_path: Path
    ) -> None:
        """The facades phase proves the answers of every heir, as the move does."""
        root, family = self._workspace(
            tmp_path,
            writer=_OWN_READER,
        )
        (family / "sheet.py").write_text(
            _FACADE.replace(
                "\n\n\nclass FlextSampleUtilitiesSheet:",
                "\n\nfrom flext_sample._utilities._sheet.writer import"
                " FlextSampleUtilitiesSheetWriter\n\n\n"
                "class FlextSampleUtilitiesSheet(FlextSampleUtilitiesSheetWriter):",
            ),
            encoding=c.DEFAULT_ENCODING,
        )
        (family.parent / "heir.py").write_text(
            _HEIR,
            encoding=c.DEFAULT_ENCODING,
        )
        before = {path: path.read_bytes() for path in family.rglob("*.py")}
        with (
            FlextInfraRopeWorkspace.open_workspace(root) as rope,
            FlextInfraTestRunner.nodes.raises(
                e.OperationError, match=r"heir\.py:\d+ .*'_sheet_text'"
            ),
        ):
            FlextInfraCodemodLoopPhaseFacadeComponents.apply(root, rope)
        tm.that({path: path.read_bytes() for path in family.rglob("*.py")}, eq=before)

    def test_an_override_written_after_the_calls_is_refused(
        self, tmp_path: Path
    ) -> None:
        """The heir of a settled subfacade changes nothing in a called part."""
        root, family = self._workspace(tmp_path, writer=_OWN_READER)
        with FlextInfraRopeWorkspace.open_workspace(root) as rope:
            tm.ok(FlextInfraCodemodLoopPhaseFacadeComponents.apply(root, rope))
        (family.parent / "heir.py").write_text(_HEIR, encoding=c.DEFAULT_ENCODING)
        with (
            FlextInfraRopeWorkspace.open_workspace(root) as rope,
            FlextInfraTestRunner.nodes.raises(
                e.OperationError, match=r"heir\.py:\d+ .*never sees the '_sheet_text'"
            ),
        ):
            FlextInfraCodemodLoopPhaseFacadeComponents.apply(root, rope)

    def test_a_member_inherited_from_outside_the_domain_is_never_dropped(
        self, tmp_path: Path
    ) -> None:
        """A part may extend another subfacade, whose names the calls lack."""
        root, family = self._workspace(
            tmp_path,
            writer=_WRITER.replace(
                "import decimal\n\n\n",
                "import decimal\n\n"
                "from flext_sample._utilities.paper import FlextSampleUtilitiesPaper\n"
                "\n\n",
            ).replace("SheetWriter:", "SheetWriter(FlextSampleUtilitiesPaper):"),
        )
        (family / "paper.py").write_text(
            _WRITER.replace("SheetWriter", "Paper").replace("sheet_write", "fold"),
            encoding=c.DEFAULT_ENCODING,
        )
        (family / "sheet.py").write_text(
            _FACADE.replace(
                "\n\n\nclass FlextSampleUtilitiesSheet:",
                "\n\nfrom flext_sample._utilities._sheet.writer import"
                " FlextSampleUtilitiesSheetWriter\n\n\n"
                "class FlextSampleUtilitiesSheet(FlextSampleUtilitiesSheetWriter):",
            ),
            encoding=c.DEFAULT_ENCODING,
        )
        with FlextInfraRopeWorkspace.open_workspace(root) as rope:
            tm.ok(FlextInfraCodemodLoopPhaseFacadeComponents.apply(root, rope))
        with FlextInfraRopeWorkspace.open_workspace(root) as rope:
            tm.fail(
                FlextInfraCodemodLoopPhaseFacadeComponents.apply(root, rope),
                has="fold: inherited from outside the domain",
            )

    @FlextInfraTestRunner.nodes.mark.parametrize(
        ("source", "reason"),
        [
            (
                _WRITER.replace("(name: str)", "(name: str = _NAME)").replace(
                    "\n\nclass ", '_NAME = "a"\n\n\nclass ', 1
                ),
                r"sheet_write.*reads \['_NAME'\], which only its module binds",
            ),
            (
                _WRITER.replace("    @staticmethod\n", "").replace(
                    "(name: str)", "(self, name: str)"
                ),
                r"sheet_write: a call cannot answer for it",
            ),
            (
                _WRITER
                .replace("@staticmethod", "@classmethod")
                .replace("(name: str)", "(cls, name: str)")
                .replace("str(decimal.Decimal(name))", "super().sheet_write(name)"),
                r"sheet_write: reads super\(\), which the part alone",
            ),
            (
                _READER_PART.format("cls._sheet_text(name)"),
                r"sheet_write: reads _sheet_text, which the part alone",
            ),
            (
                _READER_PART.format("(cls\n            ._sheet_text(name))"),
                r"sheet_write: reads _sheet_text, which the part alone",
            ),
            (
                _READER_PART.format("getattr(cls, '_sheet_text')(name)"),
                r"sheet_write: reads the class itself, which the part alone",
            ),
            (
                _WRITER.replace("(name: str)", "(name: str = _NAME)").replace(
                    '    """Write sheets."""\n',
                    '    """Write sheets."""\n\n    _NAME = "a"\n',
                ),
                r"sheet_write.*reads \['_NAME'\], which only its module binds",
            ),
            (
                _WRITER.replace(
                    "    @staticmethod\n",
                    "    @classmethod\n"
                    "    def sheet_total(cls) -> int:\n"
                    '        """Return the total."""\n'
                    "        return cls.sheet_count()\n\n"
                    "    @staticmethod\n",
                ),
                r"sheet_total: reads sheet_count, which the part alone",
            ),
            (
                _WRITER.replace(
                    "decimal.Decimal(name))\n",
                    "decimal.Decimal(name))\n\n    sheet_load = sheet_write\n",
                ),
                r"sheet_load: another name of sheet_write",
            ),
            (
                _WRITER.replace(
                    "import decimal\n", "import decimal\nfrom re import compile\n"
                ).replace("(name: str)", "(name: str, make: object = compile)"),
                r"reads \['compile'\], which only its module binds",
            ),
            (
                _WRITER.replace(
                    "    @staticmethod\n",
                    "    @staticmethod\n"
                    "    def _suffix() -> str:\n"
                    '        """Return the suffix."""\n'
                    '        return "s"\n\n'
                    "    @staticmethod\n",
                ),
                r"_suffix: a call hides it from src/flext_sample/reader\.py:9",
            ),
            (
                _WRITER.replace(
                    "import decimal\n",
                    "import decimal\nfrom functools import cache\n",
                ).replace("    @staticmethod\n", "    @staticmethod\n    @cache\n"),
                r"sheet_write: a call hides it from src/flext_sample/reader\.py:10",
            ),
            (
                _WRITER
                .replace(
                    "import decimal\n",
                    "import decimal\nfrom functools import cache\n",
                )
                .replace("    @staticmethod\n", "    @staticmethod\n    @cache\n")
                .replace("sheet_write", "cache_key"),
                r"cache_key: a call hides it from src/flext_sample/reader\.py:11",
            ),
            (
                _WRITER.replace("sheet_write", "list").replace(
                    "(name: str)", "(name: str, kind: type = list)"
                ),
                r"reads \['list'\], which only its module binds",
            ),
            (
                _WRITER.replace("(name: str)", "(part: str)").replace(
                    "Decimal(name)", "Decimal(part)"
                ),
                r"sheet_write: a parameter hides the called part",
            ),
            (
                _WRITER.replace(
                    '    """Write sheets."""\n',
                    '    """Write sheets."""\n\n'
                    "    class Mode:\n"
                    '        """How a sheet is written."""\n',
                ),
                r"Mode: a call cannot answer for it",
            ),
        ],
        ids=[
            "module-default",
            "instance-method",
            "super",
            "borrowed-member",
            "wrapped-receiver",
            "whole-receiver",
            "class-default",
            "sibling-member",
            "second-name",
            "rebound-builtin",
            "private-reader",
            "cache-reader",
            "cache-named-reader",
            "default-named-operation",
            "parameter-named-part",
            "nested-type",
        ],
    )
    def test_a_refused_domain_inherits_while_the_others_publish_calls(
        self,
        tmp_path: Path,
        source: str,
        reason: str,
    ) -> None:
        """The next run fails at the operation, and nothing leaves the subfacade."""
        root, family = self._workspace(tmp_path, writer=source)
        (family / "sheet.py").write_text(
            _FACADE.replace(
                "\n\n\nclass FlextSampleUtilitiesSheet:",
                "\n\nfrom flext_sample._utilities._sheet import"
                " (\n    FlextSampleUtilitiesSheetCounter,\n"
                "    FlextSampleUtilitiesSheetWriter,\n)\n\n\n"
                "class FlextSampleUtilitiesSheet(\n"
                "    FlextSampleUtilitiesSheetCounter, "
                "FlextSampleUtilitiesSheetWriter\n"
                "):",
            ),
            encoding=c.DEFAULT_ENCODING,
        )
        (family.parent / "reader.py").write_text(
            '"""Reader."""\n\n'
            "from __future__ import annotations\n\n"
            "from flext_sample._utilities import sheet\n"
            "from flext_sample._utilities.sheet import FlextSampleUtilitiesSheet\n\n\n"
            "SUFFIX = FlextSampleUtilitiesSheet._suffix()\n"
            "FlextSampleUtilitiesSheet.sheet_write.cache_clear()\n"
            "sheet.FlextSampleUtilitiesSheet.cache_key.cache_clear()\n",
            encoding=c.DEFAULT_ENCODING,
        )
        facade = family.parent / "utilities.py"
        facade.write_text(
            _ROOT.replace(
                "\n\n\n__all__: list[str] = [",
                "\n\n\nu = FlextSampleUtilities\n__all__: list[str] = ['u', ",
            ),
            encoding=c.DEFAULT_ENCODING,
        )
        (family / "_paper").mkdir()
        (family / "_paper" / c.Infra.INIT_PY).write_text(
            '"""Paper parts."""\n', encoding=c.DEFAULT_ENCODING
        )
        (family / "_paper" / "folder.py").write_text(
            _WRITER.replace("SheetWriter", "PaperFolder").replace(
                "sheet_write", "paper_fold"
            ),
            encoding=c.DEFAULT_ENCODING,
        )
        (family / "paper.py").write_text(
            _FACADE.replace("Sheet", "Paper"), encoding=c.DEFAULT_ENCODING
        )
        with FlextInfraRopeWorkspace.open_workspace(root) as rope:
            tm.ok(FlextInfraCodemodLoopPhaseFacadeComponents.apply(root, rope))
        with FlextInfraRopeWorkspace.open_workspace(root) as rope:
            tm.fail(
                FlextInfraCodemodLoopPhaseFacadeComponents.apply(root, rope),
                match=rf"src/flext_sample/\S+\.py:\d+ .*{reason}.*; its domain still",
            )
        with FlextInfraRopeWorkspace.open_workspace(root) as rope:
            for plan in rope.facade_projection(declared_files=(), selection=None).files:
                plan.path.write_bytes(tm.not_none(plan.desired_content))
        with (
            FlextInfraRopeWorkspace.open_workspace(root) as rope,
            FlextInfraTestRunner.nodes.raises(
                e.OperationError, match=rf"\S+\.py:\d+ .*{reason}.*; its domain still"
            ),
        ):
            rope.facade_projection(declared_files=(), selection=None)
        refused = (family / "sheet.py").read_text(encoding=c.DEFAULT_ENCODING)
        tm.that(refused, has="SheetCounter, FlextSampleUtilitiesSheetWriter\n):\n")
        tm.that(refused, lacks="part = ")
        tm.that(
            (family / "paper.py").read_text(encoding=c.DEFAULT_ENCODING),
            has="return part.paper_fold(name)",
        )


__all__: list[str] = ["TestsFlextInfraFacadeOperations"]
