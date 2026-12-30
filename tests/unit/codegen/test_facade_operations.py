"""A utility subfacade opens a private part only when an operation is called.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import sys
from typing import TYPE_CHECKING

from tests import (
    FlextInfraCodegenLazyInit,
    FlextInfraCodemodLoopPhaseFacadeComponents,
    FlextInfraCodemodLoopPhaseImportNormalization,
    FlextInfraRopeWorkspace,
    FlextInfraTestRunner,
    c,
    e,
    m,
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
# A part whose signature reads a class that its own module exports.
_KIND_PART = (
    _WRITER
    .replace(
        "class FlextSampleUtilitiesSheetWriter:",
        "class FlextSampleUtilitiesSheetKind:\n"
        '    """Name a kind."""\n\n\n'
        "class FlextSampleUtilitiesSheetWriter:",
    )
    .replace("(name: str)", "(name: str, kind: FlextSampleUtilitiesSheetKind)")
    .replace('["Flext', '["FlextSampleUtilitiesSheetKind", "Flext')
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


class _SheetWorkspace:
    """One package with a private domain of utility parts."""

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


class TestsFlextInfraEngineProjection:
    """An engine-backed utility inherits the actual part."""

    @staticmethod
    def test_engine_boundary_uses_real_parts_and_preserves_local_names(
        tmp_path: Path,
    ) -> None:
        """The inherited operation resolves the engine only on the first call."""
        root, package = u.Tests.create_lazy_init_workspace(
            tmp_path, project_name="flext-cli", package_name="flext_cli"
        )
        family = package / "_utilities"
        domain = family / "_xlsx"
        domain.mkdir(parents=True)
        for path in (family, domain, package / "_typings"):
            path.mkdir(exist_ok=True)
            (path / c.Infra.INIT_PY).write_text("", encoding=c.DEFAULT_ENCODING)
        (package / "_typings" / "xlsx.py").write_text(
            "class FlextCliTypesXlsx:\n    type Label = str\n\n"
            "__all__ = ['FlextCliTypesXlsx']\n",
            encoding=c.DEFAULT_ENCODING,
        )
        (package / "typings.py").write_text(
            "from flext_cli._typings import FlextCliTypesXlsx\n\n"
            "class FlextCliTypes:\n    class Cli(FlextCliTypesXlsx):\n        pass\n\n"
            "t = FlextCliTypes\n__all__ = ['FlextCliTypes', 't']\n",
            encoding=c.DEFAULT_ENCODING,
        )
        facade = family / "xlsx.py"
        facade.write_text(
            _FACADE.replace("Sample", "Cli").replace("Sheet", "Xlsx"),
            encoding=c.DEFAULT_ENCODING,
        )
        part = domain / "addresses.py"
        part.write_text(
            "from __future__ import annotations\n"
            "from openpyxl import Workbook\n"
            "from openpyxl.utils.cell import coordinate_to_tuple as locate\n\n"
            "class FlextCliUtilitiesXlsxAddresses:\n"
            "    @staticmethod\n"
            "    def address(value: str) -> tuple[int, int]:\n"
            "        return locate(value)\n\n"
            "    @staticmethod\n"
            "    def local(locate: str) -> str:\n        return locate\n\n"
            "    @staticmethod\n"
            "    def accepts(value: Workbook) -> bool:\n"
            "        return isinstance(value, Workbook)\n\n"
            "__all__ = ['FlextCliUtilitiesXlsxAddresses']\n",
            encoding=c.DEFAULT_ENCODING,
        )
        with FlextInfraRopeWorkspace.open_workspace(root) as rope:
            tm.ok(FlextInfraCodemodLoopPhaseImportNormalization.apply(root, rope))
        tm.that(
            part.read_text(encoding=c.DEFAULT_ENCODING), has="t.Cli.XlsxEngineWorkbook"
        )
        with FlextInfraRopeWorkspace.open_workspace(root) as rope:
            tm.ok(FlextInfraCodemodLoopPhaseFacadeComponents.apply(root, rope))
        with FlextInfraRopeWorkspace.open_workspace(root) as rope:
            tm.that(
                tm.ok(FlextInfraCodemodLoopPhaseImportNormalization.apply(root, rope)),
                eq=False,
            )
        result = tm.ok(
            u.Cli.run(
                (
                    sys.executable,
                    "-c",
                    (
                        "import sys\n"
                        "from flext_cli._utilities.xlsx import FlextCliUtilitiesXlsx "
                        "as X\n"
                        "from flext_cli._utilities._xlsx import "
                        "FlextCliUtilitiesXlsxAddresses as A\n"
                        "assert A in X.__mro__ and X.address is A.address\n"
                        "assert X.local('kept') == 'kept'\n"
                        "assert 'openpyxl' not in sys.modules\n"
                        "assert X.address('A1') == (1, 1)\n"
                        "from openpyxl import Workbook\n"
                        "assert X.accepts(Workbook()) and not X.accepts(None)\n"
                        "assert 'openpyxl' in sys.modules\n"
                    ),
                ),
                m.Cli.RunRequest(check=False, cwd=package.parent),
            )
        )
        tm.that(u.Cli.process_succeeded(result.outcome), eq=True, msg=result.stderr)


class TestsFlextInfraFacadeOperations(_SheetWorkspace):
    """The generated subfacade keeps the contract of its parts and their cost."""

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
                r"sheet\.py:5 PART: opened outside a generated call",
            ),
            (
                "from flext_sample._utilities import _sheet\n\n",
                "",
                "_sheet.PART",
                r"sheet\.py:5 _sheet: read as a module object",
            ),
            (
                (
                    "try:\n"
                    "    from flext_sample._utilities._sheet import PART\n"
                    "except ImportError:\n    raise\n\n"
                ),
                "",
                "PART",
                r"sheet\.py:6 PART: opened outside a generated call",
            ),
            (
                (
                    "class _Loaded:\n"
                    '    """Loaded."""\n\n'
                    "    from flext_sample._utilities._sheet import PART\n\n\n"
                ),
                "",
                "_Loaded.PART",
                r"sheet\.py:8 PART: opened outside a generated call",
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
                r"sheet\.py:12 PART: opened outside a generated call; move the code",
            ),
        ],
        ids=[
            "part-on-top",
            "folder-on-top",
            "part-in-try",
            "part-in-class-body",
            "folder-inside",
            "part-inside",
        ],
    )
    def test_an_authored_operation_never_opens_a_part(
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
        tm.fail(again, match=reason.replace("PART", name))
        tm.that(facade.read_text(encoding=c.DEFAULT_ENCODING), has="def sheet_text(")
        tm.that(
            (family / "paper.py").read_text(encoding=c.DEFAULT_ENCODING),
            has="part.paper_fold(",
        )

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
                match=r"sheet\.py:5 \w+SheetWriter: opened outside a generated call",
            )
        tm.that(facade.read_text(encoding=c.DEFAULT_ENCODING), eq=source)

    def test_a_subfacade_with_evaluated_annotations_publishes_no_call(
        self, tmp_path: Path
    ) -> None:
        """Refuse generated calls until the owner defers its annotations."""
        root, family = self._workspace(tmp_path)
        facade = family / "sheet.py"
        source = _FACADE.replace("from __future__ import annotations\n\n\n", "\n")
        facade.write_text(source, encoding=c.DEFAULT_ENCODING)
        with FlextInfraRopeWorkspace.open_workspace(root) as rope:
            tm.ok(FlextInfraCodemodLoopPhaseFacadeComponents.apply(root, rope))
        tm.that(facade.read_text(encoding=c.DEFAULT_ENCODING), eq=source)
        with FlextInfraRopeWorkspace.open_workspace(root) as rope:
            tm.fail(
                FlextInfraCodemodLoopPhaseFacadeComponents.apply(root, rope),
                match=r"sheet\.py:1 write 'from __future__ import annotations'",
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
            (
                '    """Calls to ``FlextSampleUtilitiesSheetWriter``."""\n',
                (
                    '    """Calls to ``FlextSampleUtilitiesSheetWriter``."""\n\n'
                    "    KEPT = 1\n"
                ),
            ),
            (
                '    """Calls to ``FlextSampleUtilitiesSheetWriter``."""\n',
                (
                    '    """Calls to ``FlextSampleUtilitiesSheetWriter``."""\n\n'
                    "    # Kept for the reader.\n"
                ),
            ),
            (
                "    @staticmethod\n    def sheet_write",
                "    # Kept.\n    @staticmethod\n    def sheet_write",
            ),
            (
                "class _FlextSampleUtilitiesSheetWriter:",
                "class _FlextSampleUtilitiesSheetWriter:  # Kept.",
            ),
            (
                "Calls to ``FlextSampleUtilitiesSheetWriter``.",
                "Write to ``FlextSampleUtilitiesSheetWriter``.",
            ),
            (
                "class _FlextSampleUtilitiesSheetWriter:",
                "class _FlextSampleUtilitiesSheetWriter(metaclass=type):",
            ),
            (
                "class _FlextSampleUtilitiesSheetWriter:",
                "@staticmethod\n# note\nclass _FlextSampleUtilitiesSheetWriter:",
            ),
            (
                "def sheet_write(name: str)",
                "def sheet_write(\n        name: str,  # Kept.\n    )",
            ),
        ],
        ids=[
            "only-method",
            "beside-others",
            "member",
            "comment",
            "comment-above-method",
            "comment-on-class",
            "summary",
            "metaclass",
            "decorator",
            "comment-in-signature",
        ],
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
        facade = family / "sheet.py"
        source = facade.read_text(encoding=c.DEFAULT_ENCODING)
        line = source.partition(bound.partition("\n")[0])[0].count("\n") + 1
        with FlextInfraRopeWorkspace.open_workspace(root) as rope:
            tm.ok(FlextInfraCodemodLoopPhaseFacadeComponents.apply(root, rope))
        tm.that(facade.read_text(encoding=c.DEFAULT_ENCODING), eq=source)
        with FlextInfraRopeWorkspace.open_workspace(root) as rope:
            tm.fail(
                FlextInfraCodemodLoopPhaseFacadeComponents.apply(root, rope),
                match=rf"sheet\.py:{line} sheet_write: .* binds another digits",
            )
        tm.that(facade.read_text(encoding=c.DEFAULT_ENCODING), eq=source)

    def test_a_default_reads_the_builtin_before_its_operation_takes_the_name(
        self, tmp_path: Path, native_consumer: p.Tests.NativeConsumer
    ) -> None:
        """Python evaluates the default before it binds the operation."""
        root, family = self._workspace(
            tmp_path,
            writer=_WRITER
            .replace("sheet_write", "list")
            .replace("(name: str)", "(name: str, kind: type = list)")
            .replace("decimal.Decimal(name)", "kind(name)")
            .replace("import decimal\n\n\n", "\n"),
        )
        with FlextInfraRopeWorkspace.open_workspace(root) as rope:
            tm.ok(FlextInfraCodemodLoopPhaseFacadeComponents.apply(root, rope))
        tm.that(
            (family / "sheet.py").read_text(encoding=c.DEFAULT_ENCODING),
            has="part.list(name, kind)",
        )
        native_consumer(
            f"sys.path.insert(0, {str(family.parent.parent)!r})\n"
            "from flext_sample.utilities import FlextSampleUtilities as U\n"
            "assert U.list('ab') == str(['a', 'b'])\n",
            cwd=root,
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

    @FlextInfraTestRunner.nodes.mark.parametrize(
        "receiver",
        [
            "cls, /",
            "\n        cls: type[  # receiver :)\n            object\n        ]",
            "\n        cls: type[object],  # the class, itself\n        /",
        ],
        ids=["marker", "comment-inside", "comment-before-marker"],
    )
    def test_a_positional_only_receiver_takes_its_marker_along(
        self, tmp_path: Path, native_consumer: p.Tests.NativeConsumer, receiver: str
    ) -> None:
        """A caller never passes the receiver, so neither does the call."""
        root, family = self._workspace(
            tmp_path,
            writer=_WRITER.replace("@staticmethod", "@classmethod").replace(
                "(name: str)", f"({receiver}, name: str)"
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

    def _refused_workspace(self, tmp_path: Path, source: str) -> tuple[Path, Path]:
        """Write a domain that a call cannot answer for beside one that it can.

        Returns:
            The project root and the folder of the subfacades.

        """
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
        return root, family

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
                _READER_PART.format("getattr(cls, name)(name)"),
                r"sheet_write: reads the class itself, which the part alone",
            ),
            (
                _READER_PART.format("format(cls, name)"),
                r"sheet_write: reads the class itself, which the part alone",
            ),
            (
                _READER_PART.format("name if cls is str else ''"),
                r"sheet_write: reads the class itself, which the part alone",
            ),
            (
                _READER_PART.format("cls.__name__ + name"),
                r"sheet_write: reads the class itself, which the part alone",
            ),
            (
                _READER_PART.format('getattr(cls, "__name__") + name'),
                r"sheet_write: reads the class itself, which the part alone",
            ),
            (
                _KIND_PART.replace(
                    "kind: FlextSampleUtilitiesSheetKind",
                    "kind: 'FlextSampleUtilitiesSheetKind | None'",
                ).replace('"FlextSampleUtilitiesSheetKind", ', ""),
                r"reads \['FlextSampleUtilitiesSheetKind'\], which only its module",
            ),
            (
                _WRITER.replace(
                    "    @staticmethod\n",
                    '    _inner = "i"\n\n'
                    "    @staticmethod\n"
                    "    def sheet_describe(owner: type) -> str:\n"
                    '        """Return the text of a class."""\n'
                    "        return str(owner._inner)\n\n"
                    "    @staticmethod\n",
                    1,
                ),
                r"_inner: a call hides it from src/flext_sample/_utilities/_sheet/",
            ),
            (
                _READER_PART.format('getattr(cls, "sheet_" + name)()'),
                r"sheet_write: reads the class itself, which the part alone",
            ),
            (
                _READER_PART.replace(
                    "        return {}",
                    "        _ = cls\n        return _.sheet_count()",
                ),
                r"sheet_write: reads the class itself, which the part alone",
            ),
            (
                _KIND_PART.replace(
                    "kind: FlextSampleUtilitiesSheetKind",
                    "kind: object = FlextSampleUtilitiesSheetKind",
                ),
                r"reads \['FlextSampleUtilitiesSheetKind'\], which only its module",
            ),
            (
                _KIND_PART.replace('"FlextSampleUtilitiesSheetKind", ', ""),
                r"reads \['FlextSampleUtilitiesSheetKind'\], which only its module",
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
                    "Decimal(name))\n",
                    "Decimal(name))\n\n"
                    "    @staticmethod\n"
                    "    def sheet_kind(kind: object = list) -> str:\n"
                    '        """Name one kind."""\n'
                    "        return str(kind)\n",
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
            (
                _WRITER.replace(
                    "import decimal\n",
                    "import decimal\n",
                ).replace("(name: str)", "(name: str = __name__)"),
                r"reads \['__name__'\], which only its module binds",
            ),
            (
                _WRITER.replace(
                    "import decimal\n",
                    "import decimal\n\ntry:\n    from string import digits\n"
                    "except ImportError:\n"
                    "    from string import octdigits as digits\n",
                ).replace("(name: str)", "(name: str = digits)"),
                r"reads \['digits'\], which only its module binds",
            ),
            (
                _WRITER.replace(
                    "import decimal\n",
                    "import decimal\nimport xml.dom\nimport xml.sax\n",
                ).replace("(name: str)", "(name: str = xml.dom.XML_NAMESPACE)"),
                r"reads \['xml'\], which only its module binds",
            ),
            (
                _WRITER.replace(
                    "import decimal\n",
                    "import decimal\nfrom string import digits\n\n"
                    "digits = digits[:3]\n",
                ).replace("(name: str)", "(name: str = digits)"),
                r"reads \['digits'\], which only its module binds",
            ),
        ],
        ids=[
            "module-default",
            "instance-method",
            "super",
            "borrowed-member",
            "wrapped-receiver",
            "whole-receiver",
            "handed-receiver",
            "compared-receiver",
            "receiver-name",
            "class-name-by-name",
            "quoted-internal-class",
            "handed-class",
            "computed-member",
            "read-discard",
            "evaluated-class",
            "internal-class",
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
            "module-name",
            "guarded-import",
            "two-submodules",
            "import-rebound",
        ],
    )
    def test_a_refused_domain_inherits_while_the_others_publish_calls(
        self,
        tmp_path: Path,
        source: str,
        reason: str,
    ) -> None:
        """The next run fails at the operation, and nothing leaves the subfacade."""
        root, family = self._refused_workspace(tmp_path, source)
        with FlextInfraRopeWorkspace.open_workspace(root) as rope:
            tm.ok(FlextInfraCodemodLoopPhaseFacadeComponents.apply(root, rope))
        with FlextInfraRopeWorkspace.open_workspace(root) as rope:
            tm.fail(
                FlextInfraCodemodLoopPhaseFacadeComponents.apply(root, rope),
                match=rf"src/flext_sample/\S+\.py:\d+ .*{reason}.*; its domain still",
            )
        refused = (family / "sheet.py").read_text(encoding=c.DEFAULT_ENCODING)
        tm.that(refused, has="SheetCounter, FlextSampleUtilitiesSheetWriter\n):\n")
        tm.that(refused, lacks="part = ")
        tm.that(
            (family / "paper.py").read_text(encoding=c.DEFAULT_ENCODING),
            has="return part.paper_fold(name)",
        )

    def _assert_adoption_refused(self, tmp_path: Path) -> None:
        """A pending adoption cannot publish without a valid call form."""
        root, family = self._refused_workspace(
            tmp_path, _READER_PART.format("getattr(cls, name)(name)")
        )
        target = family / "sheet.py"
        inherited = target.read_text(encoding=c.DEFAULT_ENCODING)
        target.unlink()
        with (
            FlextInfraRopeWorkspace.open_workspace(root) as rope,
            FlextInfraTestRunner.nodes.raises(
                e.OperationError, match="reads the class itself"
            ),
        ):
            declared = u.Infra.workspace_declared_sources(
                root, (), {target: inherited}, source_project=rope.rope_project
            )
            rope.domain_owner_projection(
                declared_files=declared,
                initializer=FlextInfraCodegenLazyInit.plan_candidate,
            )
        tm.that(target.exists(), eq=False)

    @FlextInfraTestRunner.nodes.mark.parametrize("adopting", [False, True])
    def test_a_refusal_never_keeps_the_projection_of_the_other_domains(
        self, tmp_path: Path, *, adopting: bool
    ) -> None:
        """A refusal blocks adoption or keeps only independent effects."""
        if adopting:
            self._assert_adoption_refused(tmp_path)
            return
        reason = "reads the class itself, which the part alone"
        root, _family = self._refused_workspace(
            tmp_path, _READER_PART.format("getattr(cls, name)(name)")
        )
        with FlextInfraRopeWorkspace.open_workspace(root) as rope:
            tm.ok(FlextInfraCodemodLoopPhaseFacadeComponents.apply(root, rope))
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


class TestsFlextInfraFacadeOperationForms(_SheetWorkspace):
    """What an author may write, name around generated calls."""

    @FlextInfraTestRunner.nodes.mark.parametrize(
        "authored",
        [
            "# Kept for the reader.",
            'print("loaded")',
            "FlextSampleUtilitiesSheet.sheet_write = staticmethod(len)",
            "LIMIT = 3",
        ],
        ids=["comment", "statement", "replaced-operation", "constant"],
    )
    def test_the_generated_header_never_covers_what_an_author_wrote(
        self, tmp_path: Path, authored: str
    ) -> None:
        """What binds no name of its own is refused at its line as well."""
        root, family = self._workspace(tmp_path)
        facade = family / "sheet.py"
        with FlextInfraRopeWorkspace.open_workspace(root) as rope:
            tm.ok(FlextInfraCodemodLoopPhaseFacadeComponents.apply(root, rope))
        source = facade.read_text(encoding=c.DEFAULT_ENCODING).replace(
            "\n__all__", f"\n{authored}\n\n__all__"
        )
        facade.write_text(source, encoding=c.DEFAULT_ENCODING)
        line = source.partition(authored)[0].count("\n") + 1
        with (
            FlextInfraRopeWorkspace.open_workspace(root) as rope,
            FlextInfraTestRunner.nodes.raises(
                e.OperationError, match=rf"sheet\.py:{line} .*beside generated calls"
            ),
        ):
            FlextInfraCodemodLoopPhaseFacadeComponents.apply(root, rope)
        tm.that(facade.read_text(encoding=c.DEFAULT_ENCODING), eq=source)

    @FlextInfraTestRunner.nodes.mark.parametrize(
        ("guard", "module", "refused"),
        [
            ("if typing.TYPE_CHECKING:\n    ", "flext_sample._utilities._sheet", ""),
            ("", "._sheet", "opened outside a generated call"),
        ],
        ids=["read-from-typing", "relative"],
    )
    def test_the_way_an_import_is_spelled_decides_nothing(
        self, tmp_path: Path, guard: str, module: str, refused: str
    ) -> None:
        """A guard read from its module opens nothing; a relative import does."""
        root, family = self._workspace(tmp_path)
        source = _FACADE.replace(
            "import annotations\n",
            "import annotations\n\nimport typing\n\n"
            f"{guard}from {module} import FlextSampleUtilitiesSheetWriter\n",
        ).replace(
            '    """Sheet operations."""\n',
            '    """Sheet operations."""\n\n'
            "    @staticmethod\n"
            "    def sheet_kind(part: FlextSampleUtilitiesSheetWriter) -> str:\n"
            '        """Return the kind."""\n'
            "        return typing.cast(str, part)\n",
        )
        (family / "sheet.py").write_text(source, encoding=c.DEFAULT_ENCODING)
        # The first run repairs the initializers before it reports a refusal.
        with FlextInfraRopeWorkspace.open_workspace(root) as rope:
            tm.ok(FlextInfraCodemodLoopPhaseFacadeComponents.apply(root, rope))
        with FlextInfraRopeWorkspace.open_workspace(root) as rope:
            settled = FlextInfraCodemodLoopPhaseFacadeComponents.apply(root, rope)
        if refused:
            tm.that(tm.fail(settled), has=refused)
        else:
            tm.that(tm.ok(settled), eq=False)

    @FlextInfraTestRunner.nodes.mark.parametrize(
        ("receiver", "body"),
        [
            ("cls", "_ = cls\n        return name"),
            ("cls", "del cls\n        return name"),
            ("cls", 'return name if hasattr(cls, "sheet_write") else ""'),
            ("cls: type[FlextSampleUtilitiesSheetWriter]", "return name"),
            ("cls", "return name\n\n    if TYPE_CHECKING:\n        sheet_root: str"),
        ],
        ids=["discarded", "deleted", "member-by-name", "annotated", "bare-annotation"],
    )
    def test_a_receiver_that_reads_nothing_else_has_a_call(
        self,
        tmp_path: Path,
        native_consumer: p.Tests.NativeConsumer,
        receiver: str,
        body: str,
    ) -> None:
        """The part alone answers all of them as the subfacade would."""
        root, family = self._workspace(
            tmp_path,
            writer=_OWN_READER
            .replace("sheet_write(cls,", f"sheet_write({receiver},")
            .replace("return cls._sheet_text(name)", body)
            .replace(
                "annotations\n", "annotations\n\nfrom typing import TYPE_CHECKING\n"
            ),
        )
        with FlextInfraRopeWorkspace.open_workspace(root) as rope:
            tm.ok(FlextInfraCodemodLoopPhaseFacadeComponents.apply(root, rope))
        native_consumer(
            f"sys.path.insert(0, {str(family.parent.parent)!r})\n"
            "from flext_sample.utilities import FlextSampleUtilities as U\n"
            "assert U.sheet_write('a') == 'a'\n",
            cwd=root,
        )

    def test_a_class_that_inherits_the_part_itself_is_no_reader_of_the_calls(
        self, tmp_path: Path, native_consumer: p.Tests.NativeConsumer
    ) -> None:
        """It keeps the private name, and composes beside the calls of the part."""
        root, family = self._workspace(tmp_path, writer=_OWN_READER)
        (family / "paper.py").write_text(
            '"""Paper."""\n\n'
            "from __future__ import annotations\n\n"
            "from flext_sample._utilities._sheet.writer import"
            " FlextSampleUtilitiesSheetWriter\n\n\n"
            "class FlextSampleUtilitiesPaper(FlextSampleUtilitiesSheetWriter):\n"
            '    """Fold paper."""\n\n'
            "    @classmethod\n"
            "    def paper_fold(cls, name: str) -> str:\n"
            '        """Return the fold."""\n'
            "        return cls._sheet_text(name) + ''.join(\n"
            "            FlextSampleUtilitiesPaper._sheet_text(cls._sheet_text(item))\n"
            "            for item in name\n"
            "        )\n\n\n"
            '__all__: list[str] = ["FlextSampleUtilitiesPaper"]\n',
            encoding=c.DEFAULT_ENCODING,
        )
        (family.parent / "utilities.py").write_text(
            _ROOT.replace(
                "import FlextSampleUtilitiesSheet\n",
                "import (\n    FlextSampleUtilitiesPaper,\n"
                "    FlextSampleUtilitiesSheet,\n)\n",
            ).replace(
                "FlextSampleUtilities(FlextSampleUtilitiesSheet)",
                "FlextSampleUtilities(\n    FlextSampleUtilitiesPaper,\n"
                "    FlextSampleUtilitiesSheet,\n)",
            ),
            encoding=c.DEFAULT_ENCODING,
        )
        for changed in (True, False):
            with FlextInfraRopeWorkspace.open_workspace(root) as rope:
                tm.that(
                    tm.ok(FlextInfraCodemodLoopPhaseFacadeComponents.apply(root, rope)),
                    eq=changed,
                )
        native_consumer(
            f"sys.path.insert(0, {str(family.parent.parent)!r})\n"
            "from flext_sample.utilities import FlextSampleUtilities as U\n"
            "assert (U.paper_fold('a'), U.sheet_write('b')) == ('aa', 'b')\n",
            cwd=root,
        )

    @FlextInfraTestRunner.nodes.mark.parametrize("mixed", [False, True])
    def test_a_sibling_that_overrides_what_the_part_reads_is_refused(
        self, tmp_path: Path, *, mixed: bool
    ) -> None:
        """The facade read the override of the other heir before the calls."""
        root, family = self._workspace(tmp_path, writer=_OWN_READER)
        (family / "sheet.py").write_text(
            self._inheriting(_FACADE, "writer"), encoding=c.DEFAULT_ENCODING
        )
        (family / "paper.py").write_text(
            _HEIR
            .replace(
                "flext_sample._utilities.sheet ",
                "flext_sample._utilities._sheet.writer ",
            )
            .replace("FlextSampleUtilitiesSheet", "FlextSampleUtilitiesSheetWriter")
            .replace("FlextSampleHeir", "FlextSampleUtilitiesPaper")
            + '\n\n__all__: list[str] = ["FlextSampleUtilitiesPaper"]\n',
            encoding=c.DEFAULT_ENCODING,
        )
        if mixed:
            paper = (family / "paper.py").read_text(encoding=c.DEFAULT_ENCODING)
            heir = "class FlextSampleUtilitiesPaper(FlextSampleUtilitiesSheetWriter):"
            (family / "paper.py").write_text(
                paper.replace(heir, "class FlextSampleUtilitiesInk:").replace(
                    "\n\n__all__",
                    f"\n\n{heir.replace('(', '(FlextSampleUtilitiesInk, ')}\n"
                    '    """Bring the text of another class."""\n\n\n__all__',
                ),
                encoding=c.DEFAULT_ENCODING,
            )
        (family.parent / "utilities.py").write_text(
            _ROOT.replace(
                "import FlextSampleUtilitiesSheet\n",
                "import (\n    FlextSampleUtilitiesPaper,\n"
                "    FlextSampleUtilitiesSheet,\n)\n",
            ).replace(
                "(FlextSampleUtilitiesSheet)",
                "(\n    FlextSampleUtilitiesSheet,\n    FlextSampleUtilitiesPaper,\n)",
            ),
            encoding=c.DEFAULT_ENCODING,
        )
        with (
            FlextInfraRopeWorkspace.open_workspace(root) as rope,
            FlextInfraTestRunner.nodes.raises(
                e.OperationError,
                match=r"never sees the '_sheet_text' of \w+(?:Paper|Ink)",
            ),
        ):
            FlextInfraCodemodLoopPhaseFacadeComponents.apply(root, rope)

    @FlextInfraTestRunner.nodes.mark.parametrize(
        "reader",
        [
            (
                "def go(kind: type[Sheet] = Sheet) -> str:\n"
                '    """Go."""\n'
                '    return kind._sheet_text("a")\n'
            ),
            'KIND = Writer if Path else Sheet\nTEXT = KIND._sheet_text("a")\n',
            'def go(kind) -> str:\n    """Go."""\n    return kind._sheet_text("a")\n',
            'TEXT = getattr(Sheet, "_sheet_text")("a")\n',
            'TEXT = (lambda Writer: Writer._sheet_text("a"))(Sheet)\n',
            'TEXT = getattr(max({"a": [Sheet]}["a"], key=str), "_sheet_text")("a")\n',
            'TEXT = operator.attrgetter("_sheet_text")(Sheet)("a")\n',
        ],
        ids=[
            "parameter",
            "either-class",
            "unknown-object",
            "name-in-string",
            "shadowed-class",
            "computed-receiver",
            "getter",
        ],
    )
    def test_a_reader_that_may_hold_the_subfacade_is_refused(
        self, tmp_path: Path, reader: str
    ) -> None:
        """What a variable holds is not known, so its read blocks the calls."""
        root, family = self._workspace(tmp_path, writer=_OWN_READER)
        (family / "sheet.py").write_text(
            self._inheriting(_FACADE, "writer"), encoding=c.DEFAULT_ENCODING
        )
        (family.parent / "reader.py").write_text(
            '"""Reader."""\n\n'
            "from __future__ import annotations\n\n"
            "from pathlib import Path\n\n"
            "from flext_sample._utilities._sheet.writer import (\n"
            "    FlextSampleUtilitiesSheetWriter as Writer,\n)\n"
            "from flext_sample._utilities.sheet import (\n"
            f"    FlextSampleUtilitiesSheet as Sheet,\n)\n\n\n{reader}",
            encoding=c.DEFAULT_ENCODING,
        )
        result = ""
        for _run in range(2):
            with FlextInfraRopeWorkspace.open_workspace(root) as rope:
                settled = FlextInfraCodemodLoopPhaseFacadeComponents.apply(root, rope)
            result = "" if settled.success else str(settled.error)
        tm.that(result, has="_sheet_text: a call hides it from src/flext_sample/reader")

    @FlextInfraTestRunner.nodes.mark.parametrize(
        ("body", "refused"),
        [
            ("return str(cls())", ""),
            ("return str(cls()) + cls._sheet_text('a')", "_sheet_text"),
            ("return getattr(cls(), '_sheet_text')('a')", "_sheet_text"),
        ],
        ids=["no-reader", "read-by-the-heir", "read-by-name"],
    )
    def test_a_private_member_blocks_the_calls_only_if_something_reads_it(
        self, tmp_path: Path, body: str, refused: str
    ) -> None:
        """An heir that hands itself over may read any member by its name."""
        root, family = self._workspace(tmp_path, writer=_OWN_READER)
        (family / "sheet.py").write_text(
            self._inheriting(_FACADE, "writer"),
            encoding=c.DEFAULT_ENCODING,
        )
        (family.parent / "heir.py").write_text(
            '"""Heir."""\n\n'
            "from __future__ import annotations\n\n"
            "from flext_sample.utilities import FlextSampleUtilities\n\n\n"
            "class FlextSampleHeir(FlextSampleUtilities):\n"
            '    """Hand itself over."""\n\n'
            "    @classmethod\n"
            "    def heir_text(cls) -> str:\n"
            '        """Return the text."""\n'
            f"        {body}\n",
            encoding=c.DEFAULT_ENCODING,
        )
        tm.that(u.Tests.run_lazy_init(root), eq=0)
        if not refused:
            for changed in (True, False):
                with FlextInfraRopeWorkspace.open_workspace(root) as rope:
                    settled = FlextInfraCodemodLoopPhaseFacadeComponents.apply(
                        root, rope
                    )
                tm.that(tm.ok(settled), eq=changed)
            return
        reported = ""
        for _run in range(2):
            with FlextInfraRopeWorkspace.open_workspace(root) as rope:
                try:
                    settled = FlextInfraCodemodLoopPhaseFacadeComponents.apply(
                        root, rope
                    )
                except e.OperationError as error:
                    reported = str(error)
                else:
                    reported = "" if settled.success else str(settled.error)
        tm.that(reported, has=refused)

    def test_an_authored_operation_never_stands_beside_generated_calls(
        self, tmp_path: Path
    ) -> None:
        """The import law would move the import of every call to the top."""
        root, family = self._workspace(tmp_path)
        facade = family / "sheet.py"
        with FlextInfraRopeWorkspace.open_workspace(root) as rope:
            tm.ok(FlextInfraCodemodLoopPhaseFacadeComponents.apply(root, rope))
        source = facade.read_text(encoding=c.DEFAULT_ENCODING)
        tm.that(source, starts=c.Infra.AUTOGEN_HEADER)
        authored = source.replace(
            '    """Sheet operations."""\n',
            '    """Sheet operations."""\n\n'
            "    @staticmethod\n"
            "    def sheet_name(name: str) -> str:\n"
            '        """Name one sheet."""\n'
            "        return name.title()\n",
        )
        facade.write_text(authored, encoding=c.DEFAULT_ENCODING)
        with (
            FlextInfraRopeWorkspace.open_workspace(root) as rope,
            FlextInfraTestRunner.nodes.raises(
                e.OperationError,
                match=r"sheet\.py:\d+ def sheet_name\(.*move it to a part",
            ),
        ):
            FlextInfraCodemodLoopPhaseFacadeComponents.apply(root, rope)
        tm.that(facade.read_text(encoding=c.DEFAULT_ENCODING), eq=authored)

    def test_the_import_law_leaves_nothing_for_the_generator(
        self, tmp_path: Path
    ) -> None:
        """Generator, import law and generator again settle on one source."""
        root, family = self._workspace(tmp_path)
        facade = family / "sheet.py"
        with FlextInfraRopeWorkspace.open_workspace(root) as rope:
            tm.ok(FlextInfraCodemodLoopPhaseFacadeComponents.apply(root, rope))
        source = facade.read_text(encoding=c.DEFAULT_ENCODING)
        normalized = tm.ok(
            u.Infra.normalize_import_source(
                project_root=root, file_path=facade, source=source
            )
        )
        facade.write_text(normalized, encoding=c.DEFAULT_ENCODING)
        with FlextInfraRopeWorkspace.open_workspace(root) as rope:
            tm.that(
                tm.ok(FlextInfraCodemodLoopPhaseFacadeComponents.apply(root, rope)),
                eq=False,
            )
        tm.that(facade.read_text(encoding=c.DEFAULT_ENCODING), eq=source)

    @FlextInfraTestRunner.nodes.mark.parametrize(
        ("left", "answer"),
        [
            ("_sheet_erase", "name"),
            ("sheet_erase", "name"),
            ("_sheet_erase", "cls.sheet_write(name)"),
            ("sheet_erase", "cls.sheet_write(name)"),
            ("_sheet_erase", "FlextSampleUtilitiesSheet.sheet_write(name)"),
            ("sheet_erase", "FlextSampleHeir.sheet_write(name)"),
            ("sheet_erase", "super().sheet_write(name)"),
            ("sheet_erase", 'getattr(FlextSampleUtilitiesSheet, "sheet_write")(name)'),
            ("sheet_erase", 'getattr(cls, "sheet_write")(name)'),
        ],
        ids=[
            "last-unread",
            "unread",
            "last-read-by-an-heir",
            "read-by-an-heir",
            "last-read-by-name",
            "read-by-name",
            "read-by-super",
            "read-by-its-text",
            "read-by-its-text-from-an-heir",
        ],
    )
    def test_a_deleted_operation_retires_unless_authored_code_reads_it(
        self, tmp_path: Path, left: str, answer: str
    ) -> None:
        """A part with a private member alone loses the class of its calls."""
        root, family = self._workspace(tmp_path)
        facade = family / "sheet.py"
        with FlextInfraRopeWorkspace.open_workspace(root) as rope:
            tm.ok(FlextInfraCodemodLoopPhaseFacadeComponents.apply(root, rope))
        published = facade.read_text(encoding=c.DEFAULT_ENCODING)
        tm.that(published, has="part.sheet_write(")
        (family / "_sheet" / "writer.py").write_text(
            _WRITER.replace("sheet_write", left), encoding=c.DEFAULT_ENCODING
        )
        heir = (
            _HEIR
            .replace("@staticmethod", "@classmethod")
            .replace("_sheet_text(name", "heir_text(cls, name")
            .replace('f"heir {name}"', answer)
        )
        (family.parent / "heir.py").write_text(heir, encoding=c.DEFAULT_ENCODING)
        if "sheet_write" in heir:
            line = heir.partition("sheet_write")[0].count("\n") + 1
            with (
                FlextInfraRopeWorkspace.open_workspace(root) as rope,
                FlextInfraTestRunner.nodes.raises(
                    e.OperationError,
                    match=rf"sheet_write: deleted .* read from \S+heir\.py:{line}\b",
                ),
            ):
                FlextInfraCodemodLoopPhaseFacadeComponents.apply(root, rope)
            tm.that(facade.read_text(encoding=c.DEFAULT_ENCODING), eq=published)
            return
        for changed in (True, False):
            with FlextInfraRopeWorkspace.open_workspace(root) as rope:
                tm.that(
                    tm.ok(FlextInfraCodemodLoopPhaseFacadeComponents.apply(root, rope)),
                    eq=changed,
                )
        source = facade.read_text(encoding=c.DEFAULT_ENCODING)
        tm.that(source, has="part.sheet_count(")
        tm.that(source, lacks="sheet_write")

    def test_an_operation_that_its_part_now_inherits_from_outside_is_refused(
        self, tmp_path: Path
    ) -> None:
        """Moving it out of the domain is no deletion: the part still answers."""
        body = _WRITER.partition("    @staticmethod\n")[2].partition("\n\n\n")[0]
        text = "\n\n    @staticmethod\n" + body.replace("sheet_write", "sheet_text")
        root, family = self._workspace(
            tmp_path, writer=_WRITER.replace("\n\n\n__all__", f"{text}\n\n\n__all__")
        )
        facade = family / "sheet.py"
        with FlextInfraRopeWorkspace.open_workspace(root) as rope:
            tm.ok(FlextInfraCodemodLoopPhaseFacadeComponents.apply(root, rope))
        published = facade.read_text(encoding=c.DEFAULT_ENCODING)
        tm.that(published, has="part.sheet_text(")
        (family / "paper.py").write_text(
            _WRITER.replace("SheetWriter", "Paper").replace(
                "sheet_write", "sheet_text"
            ),
            encoding=c.DEFAULT_ENCODING,
        )
        (family / "_sheet" / "writer.py").write_text(
            _WRITER.replace(
                "import decimal\n\n\n",
                "import decimal\n\n"
                "from flext_sample._utilities.paper import FlextSampleUtilitiesPaper\n"
                "\n\n",
            ).replace("SheetWriter:", "SheetWriter(FlextSampleUtilitiesPaper):"),
            encoding=c.DEFAULT_ENCODING,
        )
        with (
            FlextInfraRopeWorkspace.open_workspace(root) as rope,
            FlextInfraTestRunner.nodes.raises(
                e.OperationError,
                match=r"sheet_text: \w+SheetWriter inherits it from outside",
            ),
        ):
            FlextInfraCodemodLoopPhaseFacadeComponents.apply(root, rope)
        tm.that(facade.read_text(encoding=c.DEFAULT_ENCODING), eq=published)

    @staticmethod
    @FlextInfraTestRunner.nodes.mark.parametrize(
        ("declared", "changes"),
        [(frozenset(), 0), (frozenset({"sheet_write"}), 1)],
        ids=["deleted", "declared"],
    )
    def test_a_lost_call_is_a_change_while_its_part_declares_the_operation(
        tmp_path: Path, declared: frozenset[str], changes: int
    ) -> None:
        """Only the author of the part retires what the subfacade offers."""
        facade = tmp_path / "sheet.py"
        owner: tuple[Path | None, str] = (facade, "Sheet")
        calls: tuple[Path | None, str] = (facade, "_Writer")
        part: tuple[Path | None, str] = (tmp_path / "_sheet" / "writer.py", "Writer")
        members = {
            owner: frozenset[str](),
            calls: frozenset({"sheet_write"}),
            part: declared,
        }
        nothing = dict.fromkeys(members, frozenset[str]())
        before = u.Infra.DomainLineages(
            {owner: (1, (owner, calls)), calls: (1, (calls,)), part: (1, (part,))},
            members,
            nothing,
            nothing,
            frozenset(),
        )
        after = before._replace(orders={owner: (1, (owner,)), part: (1, (part,))})
        tm.that(
            len(tuple(u.Infra.domain_lineage_changes(before, after, {}))), eq=changes
        )

    def test_a_moved_part_takes_its_generated_calls_along(self, tmp_path: Path) -> None:
        """The marked subfacade follows the module like any other reader."""
        root, family = self._workspace(tmp_path)
        (family / "_paper").mkdir()
        (family / "_paper" / c.Infra.INIT_PY).write_text(
            '"""Paper parts."""\n', encoding=c.DEFAULT_ENCODING
        )
        with FlextInfraRopeWorkspace.open_workspace(root) as rope:
            tm.ok(FlextInfraCodemodLoopPhaseFacadeComponents.apply(root, rope))
        with FlextInfraRopeWorkspace.open_workspace(root) as rope:
            plans = tm.ok(
                u.Infra.plan_module_move(
                    rope.rope_project,
                    family / "_sheet" / "writer.py",
                    family / "_paper",
                    inputs=u.Tests.module_move_inputs(rope.rope_project),
                )
            )
        tm.that([plan.path for plan in plans], has=family / "sheet.py")


__all__: list[str] = [
    "TestsFlextInfraFacadeOperationForms",
    "TestsFlextInfraFacadeOperations",
]
