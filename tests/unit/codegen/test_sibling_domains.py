"""Sibling modules that repeat a prefix become the parts of one private domain.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import flext_infra
from flext_infra.codemod.loop import FlextInfraCodemodLoopPhaseFacadeComponents
from flext_infra.workspace import FlextInfraRopeWorkspace
from tests import c, e, tm, u

if TYPE_CHECKING:
    from collections.abc import Mapping
    from pathlib import Path

    from tests import p


pytestmark = flext_infra.FlextInfraTestRunner.nodes.mark.slow

_PART = (
    '"""{name} module."""\n\n'
    "from __future__ import annotations\n\n"
    "{imports}\n"
    "class FlextSampleUtilities{name}:\n"
    '    """{name}."""\n\n'
    "    @staticmethod\n"
    "    def {method}() -> str:\n"
    '        """Name this operation."""\n'
    "        return {value}\n\n\n"
    '__all__: list[str] = ["FlextSampleUtilities{name}"]\n'
)


def _part(name: str, method: str, value: str = "", *, imports: str = "") -> str:
    """Render one utility module that declares one class with one method.

    Returns:
        The module source.

    """
    return _PART.format(
        name=name, method=method, value=value or f'"{method}"', imports=imports
    )


def _facade(name: str, *parts: str) -> str:
    """Render one utility facade that only inherits its parts.

    Returns:
        The module source.

    """
    names = ", ".join(f"FlextSampleUtilities{part}" for part in parts)
    return (
        f'"""{name} facade."""\n\nfrom __future__ import annotations\n\n'
        f"from flext_sample._utilities import {names}\n\n\n"
        f'class FlextSampleUtilities{name}({names}):\n    """{name}."""\n\n\n'
        f'__all__: list[str] = ["FlextSampleUtilities{name}"]\n'
    )


_READER = "FlextSampleUtilitiesSheetReader"
_WRITER = "FlextSampleUtilitiesSheetWriter"
_SOURCES = {
    "sheet_reader.py": _part("SheetReader", "read"),
    "sheet_writer.py": _part(
        "SheetWriter",
        "write",
        f'"write after " + {_READER}.read()',
        imports=f"from flext_sample._utilities import {_READER}\n\n",
    ),
}
_CONSUMER = f'''"""Consumer of flext_sample/_utilities/sheet_reader.py."""

from __future__ import annotations

from importlib import import_module
from typing import TYPE_CHECKING

import flext_sample._utilities.sheet_reader as aliased

if TYPE_CHECKING:
    from flext_sample._utilities import sheet_writer
    from flext_sample._utilities.sheet_reader import {_READER}


def describe(
    first: "sheet_writer.{_WRITER}", second: "{_READER}"
) -> str:
    """Read through each kind of reference."""
    from flext_sample._utilities import sheet_writer as local

    named = import_module("flext_sample._utilities.sheet_reader")
    return "/".join((
        local.{_WRITER}.write(),
        aliased.{_READER}.read(),
        named.{_READER}.read(),
    ))


__all__: list[str] = ["describe"]
'''
_PACKAGE_CONSUMER = f'''"""Consumer of the package and of the family."""

from __future__ import annotations

from ._utilities._sheet_reader import {_READER}Deep


def describe() -> str:
    """Read through relative and local imports."""
    from flext_sample._utilities import {_WRITER}
    from flext_sample._utilities._sheet_reader import {_READER}Deep as Local

    return "/".join(({_READER}Deep.deep(), Local.deep(), {_WRITER}.write()))


__all__: list[str] = ["describe"]
'''
_BINDER = (
    '"""Consumer."""\n\nfrom __future__ import annotations\n\npart = None\n\n{bind}\n'
    f"NAMES = ({_READER!r}, part)\n"
)
_READER_PACKAGE = {
    f"_sheet_reader/{c.Infra.INIT_PY}": '"""Reader parts."""\n',
    "_sheet_reader/deep.py": _part("SheetReaderDeep", "deep"),
}
_LAYOUTS = [
    flext_infra.FlextInfraTestRunner.nodes.param(
        {
            "reader.py": _part("Reader", "own"),
            "sheet_reader.py": _part(
                "SheetReader", "read", "FlextSampleUtilitiesReader.own()"
            ).replace(
                "        return",
                "        from .reader import FlextSampleUtilitiesReader\n\n"
                "        return",
            ),
        },
        {"reader.py", "sheet.py", "_sheet/reader.py", "_sheet/writer.py"},
        "from flext_sample._utilities import FlextSampleUtilitiesReader\n"
        "assert FlextSampleUtilitiesReader.own() == 'own'\n",
        id="name-of-a-sibling",
    ),
    flext_infra.FlextInfraTestRunner.nodes.param(
        {
            "sheet_style_font.py": _part("SheetStyleFont", "font"),
            "sheet_style_color.py": _part(
                "SheetStyleColor",
                "color",
                "YAML.__name__",
                imports="from ruamel.yaml import YAML\n\n",
            ),
        },
        {
            "sheet.py",
            "_sheet/reader.py",
            "_sheet/writer.py",
            "_sheet/style.py",
            f"_sheet/_style/{c.Infra.INIT_PY}",
            "_sheet/_style/font.py",
            "_sheet/_style/color.py",
        },
        "assert (Sheet.font(), Sheet.color()) == ('font', 'YAML')\n",
        id="nested-domain",
    ),
    flext_infra.FlextInfraTestRunner.nodes.param(
        {
            "../consumer.py": _CONSUMER,
            "../../../settings.yaml": (
                f"# Settings.\none: name=flext_sample._utilities.sheet_reader.{_READER}"
                "\ntwo: [src/flext_sample/_utilities/sheet_writer.py]\n"
            ),
            "other.py": _part("Other", "other"),
            "../family.py": (
                '"""Reader of the package object."""\n\n'
                "from __future__ import annotations\n\n"
                "from flext_sample import _utilities, consumer\n\n\n"
                "def every() -> str:\n"
                '    """Read moved and unmoved names, one through a local import."""\n'
                "    from flext_sample import _utilities as local\n\n"
                f"    first = _utilities.{_READER}.read() + local.{_WRITER}.write()\n"
                "    return first + _utilities.FlextSampleUtilitiesOther.other()\n\n\n"
                '__all__: list[str] = ["consumer", "every"]\n'
            ),
            "../authored/__init__.py": (
                '"""Authored package that reads the family."""\n\n'
                "import flext_sample\n"
                f"from flext_sample._utilities import {_READER}\n\n"
                f"VALUE = {_READER}.read()\n"
                "PACKAGE = flext_sample.__name__\n"
            ),
        },
        {"other.py", "sheet.py", "_sheet/reader.py", "_sheet/writer.py"},
        "import typing\n"
        "from flext_sample.family import every\n"
        "assert every() == 'readwrite after readother'\n"
        "from pathlib import Path\n"
        "from flext_sample import consumer\n"
        "assert consumer.describe(None, None) == 'write after read/read/read'\n"
        "from flext_sample.authored import PACKAGE, VALUE\n"
        "assert (PACKAGE, VALUE) == ('flext_sample', 'read')\n"
        "source = Path(consumer.__file__).read_text(encoding='utf-8')\n"
        "assert 'sheet_' not in source, source\n"
        "assert Path('settings.yaml').read_text(encoding='utf-8') == (\n"
        "    '# Settings.\\none: name=flext_sample._utilities._sheet.reader.'\n"
        f"    '{_READER}\\n'\n"
        "    'two: [src/flext_sample/_utilities/_sheet/writer.py]\\n'\n"
        ")\n"
        "typing.TYPE_CHECKING = True\n"
        "import importlib\n"
        "hints = typing.get_type_hints(importlib.reload(consumer).describe)\n"
        "assert issubclass(Sheet, (hints['first'], hints['second']))\n",
        id="consumer-outside",
    ),
    flext_infra.FlextInfraTestRunner.nodes.param(
        {
            "sheet_table.py": _part("SheetTable", "table", '"flext_sample".upper()'),
        },
        {"sheet.py", "_sheet/reader.py", "_sheet/table.py", "_sheet/writer.py"},
        "assert Sheet.table() == 'FLEXT_SAMPLE'\n",
        id="module-that-names-its-package",
    ),
    flext_infra.FlextInfraTestRunner.nodes.param(
        {
            **_READER_PACKAGE,
            "other.py": _part("Other", "other"),
            f"_sheet_reader/{c.Infra.INIT_PY}": (
                '"""Reader parts."""\n\n'
                "from ..other import FlextSampleUtilitiesOther\n"
                "from .deep import FlextSampleUtilitiesSheetReaderDeep\n\n"
                "__all__ = [\n"
                '    "FlextSampleUtilitiesOther",\n'
                '    "FlextSampleUtilitiesSheetReaderDeep",\n'
                "]\n"
            ),
            "../consumer.py": _PACKAGE_CONSUMER,
            "sheet_reader.py": _part(
                "SheetReader",
                "read",
                '"read " + FlextSampleUtilitiesSheetReaderDeep.deep()',
                imports=(
                    "from flext_sample._utilities._sheet_reader import "
                    "FlextSampleUtilitiesSheetReaderDeep\n\n"
                ),
            ).replace(
                f"class {_READER}:",
                f"class {_READER}(FlextSampleUtilitiesSheetReaderDeep):",
            ),
        },
        {
            "other.py",
            "sheet.py",
            "_sheet/reader.py",
            "_sheet/writer.py",
            f"_sheet/_reader/{c.Infra.INIT_PY}",
            "_sheet/_reader/deep.py",
        },
        "from flext_sample.consumer import describe\n"
        "assert (Sheet.deep(), Sheet.read()) == ('deep', 'read deep')\n"
        "assert describe() == 'deep/deep/write after read deep'\n",
        id="module-with-its-package",
    ),
]


class TestsFlextInfraSiblingDomains:
    """The facade codemod gives each prefixed group its package and its facade."""

    @staticmethod
    def _workspace(tmp_path: Path, extra: Mapping[str, str]) -> tuple[Path, Path]:
        """Create one package whose utility modules spell their domain as a prefix.

        Returns:
            The repository root and its utility family directory.

        """
        root, package = u.Tests.create_lazy_init_workspace(
            tmp_path, project_name="flext-sample", package_name="flext_sample"
        )
        family = package / "_utilities"
        sources = {c.Infra.INIT_PY: '"""Utility family."""\n', **_SOURCES, **extra}
        for name, source in sources.items():
            path = family / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(source, encoding=c.DEFAULT_ENCODING)
        return root, family

    @staticmethod
    def _sources(family: Path) -> Mapping[str, bytes]:
        """Read every module of the family.

        Returns:
            Each source by its path inside the family.

        """
        return {
            path.relative_to(family).as_posix(): path.read_bytes()
            for path in family.rglob("*.py")
        }

    @staticmethod
    def _authored(root: Path) -> Mapping[Path, bytes]:
        """Read every file a refused run must leave alone.

        Returns:
            Each file of the repository outside its version control.

        """
        return {
            path: path.read_bytes()
            for path in root.rglob("*")
            if path.is_file() and ".git" not in path.parts
        }

    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        ("extra", "modules", "checks"), _LAYOUTS
    )
    def test_prefixed_siblings_compose_a_generated_facade(
        self,
        tmp_path: Path,
        native_consumer: p.Tests.NativeConsumer,
        extra: Mapping[str, str],
        modules: set[str],
        checks: str,
    ) -> None:
        """Each level owns its word once and every operation keeps its result."""
        root, family = self._workspace(tmp_path, extra)
        with FlextInfraRopeWorkspace.open_workspace(root) as rope:
            tm.ok(FlextInfraCodemodLoopPhaseFacadeComponents.apply(root, rope))
        tm.that(
            set(self._sources(family)),
            eq={c.Infra.INIT_PY, f"_sheet/{c.Infra.INIT_PY}", *modules},
        )
        native_consumer(
            f"sys.path.insert(0, {str(family.parent.parent)!r})\n"
            "from flext_sample._utilities import FlextSampleUtilitiesSheet as Sheet\n"
            f"from flext_sample._utilities._sheet import {_READER} as Reader\n"
            f"from flext_sample._utilities._sheet import {_WRITER} as Writer\n"
            "assert issubclass(Sheet, Reader) and issubclass(Sheet, Writer)\n"
            "assert Sheet.write() == 'write after ' + Sheet.read()\n" + checks,
            cwd=root,
        )

    def test_a_second_run_changes_nothing(self, tmp_path: Path) -> None:
        """A converted family is a fixed point, whatever compiled code it left."""
        compiled = "_sheet_reader/__pycache__/deep.cpython-313.pyc"
        root, family = self._workspace(tmp_path, {**_READER_PACKAGE, compiled: ""})
        runs = []
        for _ in range(2):
            with FlextInfraRopeWorkspace.open_workspace(root) as rope:
                tm.ok(FlextInfraCodemodLoopPhaseFacadeComponents.apply(root, rope))
            runs.append(self._sources(family))
        tm.that(runs[0], has="_sheet/reader.py")
        tm.that(runs[1], eq=runs[0])

    def test_modules_another_tool_names_keep_their_place(self, tmp_path: Path) -> None:
        """Pytest finds a test by its name and the generator a contract by its model."""
        header = f"{c.Infra.AUTOGEN_HEADER}\n"
        kept = {
            "../../../tests/__init__.py": '"""Tests."""\n',
            "../../../tests/_utilities/__init__.py": '"""Family."""\n',
            "../../../tests/_utilities/test_reader.py": '"""One."""\n',
            "../../../tests/_utilities/test_writer.py": '"""Two."""\n',
            "../_protocols/grid_models.py": f'{header}"""Generated contract."""\n',
            "../_protocols/grid_protocols.py": '"""Authored contract."""\n',
            "../_models/grid_models.py": '"""Lone model."""\n',
        }
        root, family = self._workspace(
            tmp_path,
            {
                **kept,
                "../_protocols/__init__.py": '"""Protocols."""\n',
                "../_models/__init__.py": '"""Models."""\n',
                "../_models/cell_row.py": '"""Row model."""\n',
                "../_models/cell_column.py": '"""Column model."""\n',
                "../_models/cell_row_font.py": '"""Font model."""\n',
                "../_protocols/cell_row.py": f'{header}"""Generated contract."""\n',
                "../_protocols/cell_row_font.py": f'{header}"""Generated."""\n',
            },
        )
        with FlextInfraRopeWorkspace.open_workspace(root) as rope:
            tm.ok(FlextInfraCodemodLoopPhaseFacadeComponents.apply(root, rope))
        for name in kept:
            tm.ok((family / name).resolve().is_file())
        for name in ("_cell/row.py", "_cell/_row/font.py"):
            tm.ok((family.parent / "_models" / name).is_file())
            tm.ok((family.parent / "_protocols" / name).is_file())
        tm.fail((family.parent / "_protocols/cell_row.py").exists())

    @staticmethod
    def _parts_and_consumer(classes: str, method: str) -> Mapping[str, str]:
        """Write a deep part, the sheet facade and a consumer with its own classes.

        Returns:
            Each module of the workspace.

        """
        return {
            "sheet_reader_deep.py": _part("SheetReaderDeep", method),
            "sheet.py": _facade(
                "Sheet", "SheetReaderDeep", "SheetWriter", "SheetReader"
            ),
            "mixin.py": _part("Mixin", "mix"),
            "../consumer.py": (
                '"""Consumer."""\n\nfrom __future__ import annotations\n\n'
                "from flext_sample._utilities import (\n"
                "    FlextSampleUtilitiesMixin as Mixin,\n"
                "    FlextSampleUtilitiesSheet as Sheet,\n"
                "    FlextSampleUtilitiesSheetReader as Reader,\n"
                "    FlextSampleUtilitiesSheetReaderDeep as Deep,\n"
                "    FlextSampleUtilitiesSheetWriter as Writer,\n"
                f")\n\n\n{classes}\n\n\n"
                '__all__: list[str] = ["All"]\n'
            ),
        }

    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        "classes",
        [
            "class All(Deep, Reader):\n    pass",
            "class All(Writer, Reader, Deep, Sheet):\n    pass",
            "class All(Reader, Mixin, Writer, Sheet, metaclass=type):\n    pass",
            (
                "class Other(Sheet):\n    pass\n\n\n"
                "class All(Deep, Writer, Other):\n    pass"
            ),
            (
                "class Outer:\n    class Part(Sheet):\n        pass\n\n"
                "    class Inner("
                "\n        Reader,  # É lido.\n        Part,\n    ):\n"
                "        pass\n\n\n"
                "All = Outer.Inner"
            ),
        ],
    )
    def test_a_class_that_listed_a_part_first_stays_valid(
        self, tmp_path: Path, native_consumer: p.Tests.NativeConsumer, classes: str
    ) -> None:
        """Its owner inherits the part now, so the class lists the owner alone."""
        root, _ = self._workspace(tmp_path, self._parts_and_consumer(classes, "deep"))
        with FlextInfraRopeWorkspace.open_workspace(root) as rope:
            tm.ok(FlextInfraCodemodLoopPhaseFacadeComponents.apply(root, rope))
        native_consumer(
            f"sys.path.insert(0, {str(root / 'src')!r})\n"
            "from flext_sample._utilities import FlextSampleUtilitiesSheet as Sheet\n"
            "from flext_sample.consumer import All\n"
            "for item in (Sheet, All):\n"
            "    assert (item.deep(), item.read()) == ('deep', 'read')\n",
            cwd=root,
        )

    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        ("classes", "method", "reason"),
        [
            (
                "class All(Deep, Reader):\n    pass",
                "read",
                r"would read 'read' from \w+SheetReader instead of \w+SheetReaderDeep",
            ),
            (
                (
                    "class Local:\n    @staticmethod\n    def deep() -> str:\n"
                    '        return "local"\n\n\n'
                    "class All(Deep, Local, Reader):\n    pass"
                ),
                "deep",
                r"would read 'deep' from Local instead of \w+SheetReaderDeep",
            ),
        ],
    )
    def test_a_class_that_would_read_another_member_is_refused(
        self, tmp_path: Path, classes: str, method: str, reason: str
    ) -> None:
        """The new order would answer from another class, so nothing moves."""
        extra = {**self._parts_and_consumer(classes, method)}
        del extra["sheet.py"]
        extra["../consumer.py"] = extra["../consumer.py"].replace(
            "    FlextSampleUtilitiesSheet as Sheet,\n", ""
        )
        root, _ = self._workspace(tmp_path, extra)
        before = self._authored(root)
        with (
            FlextInfraRopeWorkspace.open_workspace(root) as rope,
            flext_infra.FlextInfraTestRunner.nodes.raises(
                e.OperationError, match=reason
            ),
        ):
            FlextInfraCodemodLoopPhaseFacadeComponents.apply(root, rope)
        tm.that(self._authored(root), eq=before)

    def test_a_part_that_reads_its_facade_is_refused(self, tmp_path: Path) -> None:
        """Composing the part would close an import cycle, so nothing moves."""
        facade = "FlextSampleUtilitiesSheet"
        root, _ = self._workspace(
            tmp_path,
            {
                "sheet.py": _part("Sheet", "base"),
                "sheet_reader.py": _part(
                    "SheetReader",
                    "read",
                    f"{facade}.base()",
                    imports=f"from flext_sample._utilities import {facade}\n\n",
                ),
            },
        )
        before = self._authored(root)
        with (
            FlextInfraRopeWorkspace.open_workspace(root) as rope,
            flext_infra.FlextInfraTestRunner.nodes.raises(
                ValueError, match=r"runtime import cycle; nothing published"
            ),
        ):
            FlextInfraCodemodLoopPhaseFacadeComponents.apply(root, rope)
        tm.that(self._authored(root), eq=before)

    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        ("extra", "reason"),
        [
            flext_infra.FlextInfraTestRunner.nodes.param(
                {
                    f"_sheet/{c.Infra.INIT_PY}": '"""Sheet."""\n',
                    "_sheet/reader.py": _part("SheetScan", "scan"),
                },
                r"sheet_reader\.py belongs to the domain sheet, but \S+ exists",
                id="occupied",
            ),
            flext_infra.FlextInfraTestRunner.nodes.param(
                {
                    f"_sheet/{c.Infra.INIT_PY}": '"""Sheet."""\n',
                    "_sheet/sheet_reader.py": _part("SheetScan", "scan"),
                },
                r"belongs to the domain sheet, but \S+/_sheet/sheet_reader\.py exists",
                id="claimed",
            ),
            flext_infra.FlextInfraTestRunner.nodes.param(
                {"sheet_import.py": _part("SheetImport", "load")},
                r"belongs to the domain sheet, but 'import' is no module name",
                id="keyword",
            ),
            flext_infra.FlextInfraTestRunner.nodes.param(
                {**_READER_PACKAGE, "_sheet_reader/table.json": "{}"},
                r"belongs to the domain sheet, but \S+/table\.json is no Python source",
                id="data-file",
            ),
            flext_infra.FlextInfraTestRunner.nodes.param(
                {
                    "sheet_scan.py": (
                        '"""Scan."""\n\n\ndef sheet_scan() -> str:\n'
                        '    """Scan.\n\n    Returns:\n        A word.\n\n    """\n'
                        '    return "scan"\n'
                    ),
                    "../consumer.py": (
                        '"""Consumer."""\n\n'
                        'PART = "flext_sample._utilities.sheet_scan"\n'
                    ),
                },
                r"consumer\.py:3 still names a module that joined",
                id="function-as-text",
            ),
            flext_infra.FlextInfraTestRunner.nodes.param(
                {
                    "../../../settings.yaml": (
                        f"plugin: flext_sample._utilities:{_READER}\n"
                    )
                },
                r"settings\.yaml:1 still names a module that joined",
                id="class-in-configuration",
            ),
            flext_infra.FlextInfraTestRunner.nodes.param(
                {"sheet_place.py": _part("SheetPlace", "place", "__package__")},
                r"sheet_place\.py reads its own location",
                id="own-package",
            ),
            flext_infra.FlextInfraTestRunner.nodes.param(
                {"sheet_place.py": _part("SheetPlace", "place", "__file__")},
                r"but \S+/sheet_place\.py reads its own location",
                id="own-place",
            ),
            flext_infra.FlextInfraTestRunner.nodes.param(
                {
                    "../../../settings.yaml": (
                        "one: 1\nplugin: ../other/flext_sample/_utilities/"
                        "sheet_reader.py\n"
                    )
                },
                r"settings\.yaml:2 still names a module that joined",
                id="path-elsewhere-in-configuration",
            ),
            *(
                flext_infra.FlextInfraTestRunner.nodes.param(
                    {**_READER_PACKAGE, "../consumer.py": _BINDER.format(bind=bind)},
                    reason,
                    id=name,
                )
                for name, bind, reason in (
                    (
                        "package-object",
                        "from flext_sample._utilities import _sheet_reader as part",
                        r"consumer\.py:7 still names a module that joined",
                    ),
                    (
                        "star-import",
                        "from flext_sample._utilities.sheet_reader import *",
                        r"module object bound at \S+consumer\.py:7",
                    ),
                    (
                        "formatted-module",
                        (
                            "from flext_sample._utilities import sheet_reader\n"
                            f"part = f'{{sheet_reader.{_READER}.read()}}'"
                        ),
                        r"module object bound at \S+consumer\.py:7",
                    ),
                    (
                        "package-attribute",
                        (
                            "import flext_sample._utilities.other\n"
                            f"part = flext_sample._utilities.{_READER}"
                        ),
                        r"module object bound at \S+consumer\.py:8",
                    ),
                    (
                        "aliased-package-attribute",
                        (
                            "import flext_sample._utilities as family\n"
                            f"part = family.{_READER}"
                        ),
                        r"module object bound at \S+consumer\.py:8",
                    ),
                    (
                        "named-package-attribute",
                        (
                            "import flext_sample._utilities as family\n"
                            f"part = getattr(family, '{_READER}')"
                        ),
                        r"module object bound at \S+consumer\.py:8",
                    ),
                    (
                        "class-as-text",
                        f'part = "flext_sample._utilities.{_READER}.read"',
                        r"consumer\.py:7 still names a module that joined",
                    ),
                    (
                        "entry-as-text",
                        f'part = "flext_sample._utilities:{_READER}"',
                        r"consumer\.py:7 still names a module that joined",
                    ),
                    (
                        "import-as-text",
                        f'part = "from flext_sample._utilities import {_READER}"',
                        r"consumer\.py:7 still names a module that joined",
                    ),
                    (
                        "imported-package",
                        (
                            "from importlib import import_module\n"
                            f"part = import_module('flext_sample._utilities').{_READER}"
                        ),
                        r"consumer\.py:8 still names a module that joined",
                    ),
                    (
                        "keyword-package-attribute",
                        (
                            "from unittest import mock\n"
                            "import flext_sample._utilities as family\n"
                            "part = mock.patch.object("
                            f"target=family, attribute='{_READER}')"
                        ),
                        r"module object bound at \S+consumer\.py:9",
                    ),
                    (
                        "path-elsewhere",
                        'part = "../other/flext_sample/_utilities/sheet_reader.py"',
                        r"consumer\.py:7 still names a module that joined",
                    ),
                    (
                        "optional-import",
                        (
                            "try:\n    from flext_sample._utilities import sheet_reader"
                            "\nexcept ImportError:\n    sheet_reader = None"
                        ),
                        r"consumer\.py:8 still names a module that joined",
                    ),
                    (
                        "local-module",
                        "if part: import flext_sample._utilities.sheet_reader",
                        r"module object bound at \S+consumer\.py:7",
                    ),
                    (
                        "family-object",
                        "from flext_sample import _utilities as part",
                        r"module object bound at \S+consumer\.py:7",
                    ),
                )
            ),
        ],
    )
    def test_a_module_without_a_free_name_is_refused(
        self, tmp_path: Path, extra: Mapping[str, str], reason: str
    ) -> None:
        """The refusal names the module and publishes nothing."""
        root, _ = self._workspace(tmp_path, extra)
        before = self._authored(root)
        with (
            FlextInfraRopeWorkspace.open_workspace(root) as rope,
            flext_infra.FlextInfraTestRunner.nodes.raises(
                e.OperationError, match=reason
            ),
        ):
            FlextInfraCodemodLoopPhaseFacadeComponents.apply(root, rope)
        tm.that(self._authored(root), eq=before)


__all__: list[str] = ["TestsFlextInfraSiblingDomains"]
