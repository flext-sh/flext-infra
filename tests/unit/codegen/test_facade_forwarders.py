"""A subfacade imports its private domain inside each operation it publishes.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from tests import (
    FlextInfraCliModProgress,
    FlextInfraCodemodLoopPhaseFacadeComponents,
    FlextInfraRopeWorkspace,
    FlextInfraTestRunner,
    c,
    config,
    infra,
    m,
    tm,
    u,
)

if TYPE_CHECKING:
    from collections.abc import Mapping
    from pathlib import Path

    import pytest

    from tests import t


pytestmark = FlextInfraTestRunner.nodes.mark.slow

_READER = (
    '"""Reader part."""\n\n'
    "from __future__ import annotations\n\n"
    "from contextlib import contextmanager\n"
    "from typing import TYPE_CHECKING, ClassVar, overload\n\n"
    "if TYPE_CHECKING:\n"
    "    from collections.abc import Iterator, Sequence\n\n\n"
    "class FlextSampleUtilitiesSheetReader:\n"
    '    """Read a sheet."""\n\n'
    "    @staticmethod\n"
    "    def sheet_read(name: str, /, *, strict: bool = False) -> str:\n"
    '        """Read one workbook."""\n'
    '        return f"{name}:{strict}"\n\n'
    "    @staticmethod\n"
    "    def sheet_rows(*names: str, **options: str) -> Iterator[str]:\n"
    '        """Read each row.\n\n'
    "        Yields:\n"
    "            Each name, then each option.\n\n"
    '        """\n'
    "        yield from names\n"
    "        yield from options\n\n"
    "    @classmethod\n"
    "    def sheet_first[T](cls, rows: Sequence[T]) -> T:\n"
    '        """Take the first row through the class."""\n'
    "        return cls._pick(rows)\n\n"
    "    @staticmethod\n"
    "    def _pick[T](rows: Sequence[T]) -> T:\n"
    "        return rows[0]\n\n"
    "    @overload\n"
    "    @staticmethod\n"
    "    def sheet_cell(value: str) -> str: ...\n"
    "    @overload\n"
    "    @staticmethod\n"
    "    def sheet_cell(value: int) -> int: ...\n"
    "    @staticmethod\n"
    "    def sheet_cell(value: str | int) -> str | int:\n"
    '        """Read one cell."""\n'
    "        return value\n\n"
    "    @staticmethod\n"
    "    @contextmanager\n"
    "    def sheet_open(name: str) -> Iterator[str]:\n"
    '        """Open one workbook."""\n'
    "        yield name\n\n"
    "    _held: ClassVar[list[str]] = []\n\n"
    "    @classmethod\n"
    "    @contextmanager\n"
    "    def sheet_hold(cls, name: str) -> Iterator[None]:\n"
    '        """Hold one name while the context is open."""\n'
    "        cls._held.append(name)\n"
    "        try:\n"
    "            yield\n"
    "        finally:\n"
    "            cls._held.clear()\n\n"
    "    @classmethod\n"
    "    def sheet_held(cls) -> str:\n"
    '        """Read what the open context holds."""\n'
    '        return ",".join(cls._held)\n\n\n'
    '__all__: list[str] = ["FlextSampleUtilitiesSheetReader"]\n'
)
_WRITER = (
    '"""Writer part."""\n\n'
    "from __future__ import annotations\n\n"
    "from flext_sample._utilities._sheet import FlextSampleUtilitiesSheetReader\n\n\n"
    "class FlextSampleUtilitiesSheetWriter:\n"
    '    """Write a sheet."""\n\n'
    "    @classmethod\n"
    "    def sheet_write(cls, name: str) -> str:\n"
    '        """Write one workbook."""\n'
    '        return "w" + FlextSampleUtilitiesSheetReader.sheet_read(name)\n\n'
    "    @staticmethod\n"
    "    async def sheet_send(name: str) -> str:\n"
    '        """Send one workbook."""\n'
    "        return name\n\n"
    "    @staticmethod\n"
    "    def sheet_log(amount: object) -> None:\n"
    '        """Log one amount."""\n'
    "        print(amount)\n\n"
    "    @staticmethod\n"
    '    @FlextSampleUtilitiesSheetReader.sheet_hold("held")\n'
    "    def sheet_inside(name: str) -> str:\n"
    '        """Run inside the context that decorates it."""\n'
    "        return name + FlextSampleUtilitiesSheetReader.sheet_held()\n\n"
    "    @staticmethod\n"
    "    def sheet_strip_invented_table_before_front_matter(content: str) -> str:\n"
    '        """Strip under a name that fills the line."""\n'
    "        return content.strip()\n\n\n"
    '__all__: list[str] = ["FlextSampleUtilitiesSheetWriter"]\n'
)
_IMPORTS = (
    '"""Sheet boundary."""\n\n'
    "from __future__ import annotations\n\n"
    "from flext_sample._utilities._sheet import (\n"
    "    FlextSampleUtilitiesSheetReader,\n"
    "    FlextSampleUtilitiesSheetWriter,\n"
    ")\n\n\n"
)
_ALL = '\n\n__all__: list[str] = ["FlextSampleUtilitiesSheet"]\n'
_INHERITED = (
    _IMPORTS
    + "class FlextSampleUtilitiesSheet(\n"
    + "    FlextSampleUtilitiesSheetWriter, FlextSampleUtilitiesSheetReader\n"
    + "):\n"
    + '    """Sheet operations."""\n\n'
    + "    @staticmethod\n"
    + "    def sheet_name() -> str:\n"
    + '        """Name the format."""\n'
    + '        return "sheet"\n'
    + _ALL
)
# A second domain, whose subfacade is written by hand.
_NOTE = {
    f"_note/{c.Infra.INIT_PY}": '"""Note parts."""\n',
    "_note/lines.py": (
        '"""Line part."""\n\n'
        "from __future__ import annotations\n\n\n"
        "class FlextSampleUtilitiesNoteLines:\n"
        '    """Read notes."""\n\n'
        "    @staticmethod\n"
        "    def note_read(name: str, *, strict: bool = False) -> str:\n"
        '        """Read one note."""\n'
        '        return f"{name}:{strict}"\n\n'
        "    @staticmethod\n"
        "    def note_known(name: str) -> bool:\n"
        '        """Serve the other part only."""\n'
        "        return bool(name)\n\n\n"
        '__all__: list[str] = ["FlextSampleUtilitiesNoteLines"]\n'
    ),
    "_note/pages.py": (
        '"""Page part."""\n\n'
        "from __future__ import annotations\n\n"
        "from flext_sample._utilities._note import FlextSampleUtilitiesNoteLines\n\n\n"
        "class FlextSampleUtilitiesNotePages:\n"
        '    """Write notes."""\n\n'
        "    @staticmethod\n"
        "    def note_write(name: str) -> str:\n"
        '        """Write one note."""\n'
        '        return "w" if FlextSampleUtilitiesNoteLines.note_known(name) else ""\n'
        "\n\n"
        '__all__: list[str] = ["FlextSampleUtilitiesNotePages"]\n'
    ),
    "note.py": (
        '"""Note boundary."""\n\n'
        "from __future__ import annotations\n\n"
        "from functools import cache\n\n"
        "from flext_sample._utilities import _note\n"
        "from flext_sample._utilities._note import FlextSampleUtilitiesNoteLines\n"
        "from flext_sample._utilities._note import FlextSampleUtilitiesNotePages\n\n\n"
        "class FlextSampleUtilitiesNote:\n"
        '    """Note operations."""\n\n'
        "    @staticmethod\n"
        "    def read_once() -> str:\n"
        '        """Start with a decorated function."""\n\n'
        "        @cache\n"
        "        def once() -> str:\n"
        '            return FlextSampleUtilitiesNoteLines.note_read("a")\n\n'
        "        return once()\n\n"
        "    @staticmethod\n"
        "    def read_strictly(name: str) -> str:\n"
        '        """Read with a choice of its own."""\n'
        "        return FlextSampleUtilitiesNoteLines.note_read(name, strict=True)\n\n"
        "    @staticmethod\n"
        "    def write_loudly(name: str) -> str:\n"
        '        """Write through the module object."""\n'
        "        return "
        "_note.FlextSampleUtilitiesNotePages.note_write(name).upper()\n\n"
        "    @staticmethod\n"
        "    def note_write(name: str) -> str:\n"
        '        """Pass the call on."""\n'
        "        return FlextSampleUtilitiesNotePages.note_write(name)\n\n\n"
        '__all__: list[str] = ["FlextSampleUtilitiesNote"]\n'
    ),
}
_READ = (
    "    @staticmethod\n"
    "    def sheet_read(name: str, /, *, strict: bool = False) -> str:\n"
    '        """Read one workbook."""\n'
    "        from flext_sample._utilities._sheet import FlextSampleUtilitiesSheetReader"
    "\n\n"
    "        return FlextSampleUtilitiesSheetReader.sheet_read(name, strict=strict)\n"
)
# The call through the class would take 94 columns before its first argument.
_LONG = (
    "        from flext_sample._utilities._sheet import FlextSampleUtilitiesSheetWriter"
    "\n\n"
    "        domain = FlextSampleUtilitiesSheetWriter\n"
    "        return domain.sheet_strip_invented_table_before_front_matter(content)\n"
)
_SHAPES = (
    '"""One member of each shape a method cannot publish."""\n\n'
    "from __future__ import annotations\n\n"
    "from functools import cache\n"
    "from pathlib import Path as Place, PurePath as Iterator\n\n"
    "from flext_sample._utilities._sheet import FlextSampleUtilitiesSheetReader\n\n"
    "_LIMIT = 1\n\n\n"
    "class FlextSampleUtilitiesSheetShapes:\n"
    '    """Shapes."""\n\n'
    '    MODE = "text"\n\n'
    "    class Row:\n"
    '        """Nested."""\n\n'
    "    @property\n"
    "    def size(self) -> int:\n"
    '        """Read a size."""\n'
    "        return 1\n\n"
    "    def grow(self) -> int:\n"
    '        """Use an instance."""\n'
    "        return 1\n\n"
    "    @classmethod\n"
    "    def label(cls) -> str:\n"
    '        """Name the class."""\n'
    "        return cls.__name__\n\n"
    "    @classmethod\n"
    "    def parent(cls) -> str:\n"
    '        """Use the next class."""\n'
    "        return super().__name__\n\n"
    "    @classmethod\n"
    "    def tagged(cls) -> str:\n"
    '        """Read a member the facade declares again."""\n'
    "        return cls.sheet_name()\n\n"
    "    @staticmethod\n"
    "    def sheet_name() -> str:\n"
    '        """Name the part."""\n'
    '        return "part"\n\n'
    "    @staticmethod\n"
    "    def limited(limit: int = _LIMIT) -> int:\n"
    '        """Default to a name of this module."""\n'
    "        return limit\n\n"
    "    @staticmethod\n"
    "    def forgotten() -> int:\n"
    '        """Serve nobody."""\n'
    "        return 1\n\n"
    "    @staticmethod\n"
    "    def preset(part: object = FlextSampleUtilitiesSheetReader) -> object:\n"
    '        """Default to another part."""\n'
    "        return part\n\n"
    "    @staticmethod\n"
    "    @cache\n"
    "    def cached() -> int:\n"
    '        """Keep the first answer."""\n'
    "        return 1\n\n"
    "    @staticmethod\n"
    "    def placed(place: Place) -> bool:\n"
    '        """Name a type the subfacade binds to another one."""\n'
    "        return bool(place)\n\n"
    "    @staticmethod\n"
    "    def _suffix() -> str:\n"
    '        """Serve the subfacade itself."""\n'
    '        return "sheet"\n\n'
    "    type _Replay = int\n\n"
    "    @staticmethod\n"
    "    def replayed(plan: _Replay) -> bool:\n"
    '        """Name a private alias of this class."""\n'
    "        return bool(plan)\n\n"
    "    @staticmethod\n"
    "    def walked(path: Iterator) -> bool:\n"
    '        """Name what another part imports from elsewhere."""\n'
    "        return bool(path)\n\n\n"
    '__all__: list[str] = ["FlextSampleUtilitiesSheetShapes"]\n'
)
_SHAPES_FACADE = (
    '"""Sheet boundary."""\n\n'
    "from __future__ import annotations\n\n"
    "from pathlib import PurePath as Place\n\n"
    "from flext_sample._utilities._sheet import (\n"
    "    FlextSampleUtilitiesSheetReader,\n"
    "    FlextSampleUtilitiesSheetShapes,\n"
    "    FlextSampleUtilitiesSheetWriter,\n"
    ")\n\n\n"
    "class FlextSampleUtilitiesSheet(\n"
    "    FlextSampleUtilitiesSheetWriter,\n"
    "    FlextSampleUtilitiesSheetShapes,\n"
    "    FlextSampleUtilitiesSheetReader,\n"
    "):\n"
    '    """Sheet operations."""\n\n'
    "    @staticmethod\n"
    "    def sheet_name() -> str:\n"
    '        """Name the format."""\n'
    "        return FlextSampleUtilitiesSheet._suffix()\n\n"
    "    @staticmethod\n"
    "    def sheet_place() -> Place:\n"
    '        """Name another type as the part does."""\n'
    "        return Place()\n\n"
    "    @staticmethod\n"
    "    def sheet_rows(*names: object, **options: object) -> object:\n"
    '        """Pass the call on under other types."""\n'
    "        return FlextSampleUtilitiesSheetReader.sheet_rows(*names, **options)\n\n"
    "    @staticmethod\n"
    "    def sheet_gone() -> str:\n"
    '        """Publish an operation its part lost."""\n'
    "        from flext_sample._utilities._sheet import FlextSampleUtilitiesSheetReader"
    "\n\n"
    "        return FlextSampleUtilitiesSheetReader.sheet_gone()\n" + _ALL
)
_SHAPES_CONSUMER = (
    '"""Reader of every shape but the forgotten one."""\n\n'
    "from __future__ import annotations\n\n"
    "from flext_sample._utilities import FlextSampleUtilitiesSheet as Sheet\n\n"
    "USED = (\n"
    "    Sheet.MODE,\n    Sheet.Row,\n    Sheet.size,\n    Sheet.grow,\n"
    "    Sheet.label,\n    Sheet.parent,\n    Sheet.tagged,\n    Sheet.limited,\n"
    "    Sheet.preset,\n    Sheet.cached,\n    Sheet.placed,\n"
    "    Sheet.replayed,\n    Sheet.walked,\n"
    ")\n"
)
_EAGER = (
    '"""Sheet boundary."""\n\n'
    "from __future__ import annotations\n\n"
    "from flext_sample._utilities import _sheet\n"
    "from flext_sample._utilities._sheet import FlextSampleUtilitiesSheetReader\n\n\n"
    "class FlextSampleUtilitiesSheet:\n"
    '    """Sheet operations."""\n\n'
    "    Reader = FlextSampleUtilitiesSheetReader\n\n"
    "    @staticmethod\n"
    "    def typed(part: _sheet.FlextSampleUtilitiesSheetWriter) -> object:\n"
    '        """Name a part through the module object."""\n'
    "        return part\n" + _ALL
)
_HEIR = (
    '"""Another domain."""\n\n'
    "from __future__ import annotations\n\n"
    "from flext_sample._utilities._sheet import FlextSampleUtilitiesSheetReader\n\n\n"
    "class FlextSampleUtilitiesOther(FlextSampleUtilitiesSheetReader):\n"
    '    """Extend a part of the sheet domain."""\n\n\n'
    '__all__: list[str] = ["FlextSampleUtilitiesOther"]\n'
)


@FlextInfraTestRunner.nodes.mark.usefixtures(
    "rope_runtime", "codegen_render_runtime", "import_normalization_runtime"
)
class TestsFlextInfraFacadeForwarders:
    """Prove what a subfacade publishes, loads and refuses."""

    @staticmethod
    def _workspace(tmp_path: Path, extra: Mapping[str, str]) -> tuple[Path, Path]:
        """Create one package whose ``_sheet`` domain a subfacade publishes.

        Returns:
            The repository root and its utility family directory.

        """
        root, package = u.Tests.create_lazy_init_workspace(
            tmp_path, project_name="flext-sample", package_name="flext_sample"
        )
        family = package / "_utilities"
        sources = {
            "_sheet/reader.py": _READER,
            "_sheet/writer.py": _WRITER,
            f"_sheet/{c.Infra.INIT_PY}": '"""Sheet parts."""\n',
            c.Infra.INIT_PY: '"""Utility family."""\n',
            "sheet.py": _INHERITED,
            **extra,
        }
        for name, source in sources.items():
            path = family / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(source, encoding=c.DEFAULT_ENCODING)
        return root, family

    @staticmethod
    def _apply(root: Path) -> bool:
        """Run the public phase over the whole workspace.

        Returns:
            Whether the run changed any source.

        """
        with FlextInfraRopeWorkspace.open_workspace(root) as rope:
            return tm.ok(FlextInfraCodemodLoopPhaseFacadeComponents.apply(root, rope))

    @FlextInfraTestRunner.nodes.fixture(scope="class")
    @classmethod
    def published(cls, tmp_path_factory: t.Tests.TempPathFactory) -> tuple[Path, Path]:
        """Run the phase once over both accepted subfacades, for every test.

        Returns:
            The repository root and the utility family.

        """
        root, family = cls._workspace(tmp_path_factory.mktemp("published"), _NOTE)
        tm.that(cls._apply(root), eq=True)
        return root, family

    @staticmethod
    def test_inherited_operations_import_their_part_on_use(
        published: tuple[Path, Path],
    ) -> None:
        """Opening the subfacade loads no part and every call answers as before.

        Nothing in this repository reads the operations: a library's readers live
        in others, so each one is published all the same.
        """
        root, family = published
        facade = (family / "sheet.py").read_text(encoding=c.DEFAULT_ENCODING)
        # The import rule admits only a module that opens with the marker.
        tm.that(facade.startswith(c.Infra.AUTOGEN_MARKER), eq=True)
        tm.that(facade, has=["class FlextSampleUtilitiesSheet:\n", _READ])
        # An import of the private package only exists inside a method.
        tm.that(facade, lacks="\nfrom flext_sample._utilities._sheet")
        tm.that(facade.count("def sheet_cell("), eq=3)
        u.Tests.run_lazy_init_probe(
            "import asyncio, sys\n"
            "from flext_sample._utilities import FlextSampleUtilitiesSheet as Sheet\n"
            "loaded = [n for n in sys.modules if n.startswith("
            "'flext_sample._utilities._sheet')]\n"
            "assert not loaded, loaded\n"
            "assert Sheet.sheet_name() == 'sheet'\n"
            "assert Sheet.sheet_read('a', strict=True) == 'a:True'\n"
            "assert list(Sheet.sheet_rows('a', b='c')) == ['a', 'b']\n"
            "assert Sheet.sheet_first(['a', 'b']) == 'a'\n"
            "assert Sheet.sheet_cell(3) == 3\n"
            "with Sheet.sheet_open('a') as opened:\n"
            "    assert opened == 'a'\n"
            "assert Sheet.sheet_write('a') == 'wa:False'\n"
            "assert asyncio.run(Sheet.sheet_send('a')) == 'a'\n"
            "assert Sheet.sheet_log('a') is None\n"
            "assert Sheet.sheet_inside('in ') == 'in held'\n"
            "assert Sheet.sheet_held() == ''\n"
            "strip = Sheet.sheet_strip_invented_table_before_front_matter\n"
            "assert strip(' a ') == 'a'\n",
            python_paths=(str(family.parent.parent),),
            cwd=root,
        )

    @staticmethod
    def test_a_long_name_fits_the_line_the_linter_admits(
        published: tuple[Path, Path],
    ) -> None:
        """The formatter keeps the written text and the linter accepts it."""
        _root, family = published
        facade = family / "sheet.py"
        tm.that(facade.read_text(encoding=c.DEFAULT_ENCODING), has=_LONG)
        ruff = config.Infra.codegen.make.ruff
        for surface in (
            (c.Infra.FORMAT, *ruff.format_check),
            (c.Infra.CHECK, *ruff.lint_check, "--select", "E501"),
        ):
            tm.ok(u.Infra.ruff_files(surface, (facade,)))

    def test_a_second_run_writes_nothing(self, published: tuple[Path, Path]) -> None:
        """The generated form is the fixed point of its own generator."""
        root, family = published
        facades = (family / "sheet.py", family / "note.py")
        texts = [path.read_text(encoding=c.DEFAULT_ENCODING) for path in facades]
        before = {path: path.stat().st_mtime_ns for path in root.rglob("*.py")}
        changed = self._apply(root)
        tm.that(
            [path.read_text(encoding=c.DEFAULT_ENCODING) for path in facades], eq=texts
        )
        tm.that(changed, eq=False)
        tm.that(
            {path: path.stat().st_mtime_ns for path in root.rglob("*.py")}, eq=before
        )

    @staticmethod
    def test_an_authored_method_keeps_its_behavior_and_imports_on_use(
        published: tuple[Path, Path],
    ) -> None:
        """Only the import moves, by name even where a module object was read."""
        _root, family = published
        facade = (family / "note.py").read_text(encoding=c.DEFAULT_ENCODING)
        tm.that(facade.startswith(c.Infra.AUTOGEN_MARKER), eq=True)
        tm.that(
            facade,
            has=[
                "note_read(name, strict=True)",
                (
                    '        """Start with a decorated function."""\n'
                    "        from flext_sample._utilities._note import "
                    "FlextSampleUtilitiesNoteLines\n\n        @cache\n"
                ),
                "return FlextSampleUtilitiesNotePages.note_write(name).upper()\n",
            ],
        )
        tm.that(facade, lacks=["import _note", "\nfrom flext_sample"])

    @staticmethod
    def test_a_subfacade_gains_no_name_it_never_published(
        published: tuple[Path, Path],
    ) -> None:
        """What only the domain or an authored method reads stays private."""
        _root, family = published
        facade = (family / "note.py").read_text(encoding=c.DEFAULT_ENCODING)
        tm.that(facade.count("def note_write("), eq=1)
        tm.that(facade, lacks=["def note_read(", "def note_known("])

    def test_a_generation_keeps_the_published_subfacades(
        self, published: tuple[Path, Path]
    ) -> None:
        """The codemod rules of a generation leave the import on use in place."""
        root, _family = published
        before = {path: path.read_bytes() for path in root.rglob("*.py")}
        for rule in c.Infra.GENERATION_RULE_IDS:
            request = m.Infra.ModCommand(repository_root=root, rule_id=rule)
            tm.ok(infra.mod(request, FlextInfraCliModProgress()))
        tm.that({path: path.read_bytes() for path in root.rglob("*.py")}, eq=before)
        tm.that(self._apply(root), eq=False)

    @FlextInfraTestRunner.nodes.mark.parametrize(
        ("extra", "reasons"),
        [
            FlextInfraTestRunner.nodes.param(
                {
                    "_sheet/shapes.py": _SHAPES,
                    "sheet.py": _SHAPES_FACADE,
                    "../shapes_consumer.py": _SHAPES_CONSUMER,
                },
                (
                    "shapes.py:16: {}Shapes.MODE is a class attribute",
                    "shapes.py:18: {}Shapes.Row is a nested class, read at ",
                    "flext_sample/shapes_consumer.py:9",
                    "shapes.py:22: {}Shapes.size is a property",
                    "shapes.py:26: {}Shapes.grow is an instance method",
                    "shapes.py:31: {}Shapes.label uses the class it is called on",
                    "shapes.py:36: {}Shapes.parent uses the class it is called on",
                    (
                        "shapes.py:41: {}Shapes.tagged reads sheet_name, "
                        "which {} overrides at "
                    ),
                    "_utilities/sheet.py:22",
                    "shapes.py:51: {}Shapes.limited has _LIMIT in its signature",
                    "shapes.py:61: {}Shapes.preset has {}Reader in its signature",
                    "shapes.py:67: {}Shapes.cached is decorated with cache",
                    (
                        "shapes.py:72: {}Shapes.placed has Place in its signature, "
                        "another name in the subfacade"
                    ),
                    "shapes.py:77: {}Shapes._suffix is private and {} reads it at ",
                    "_utilities/sheet.py:24",
                    "shapes.py:84: {}Shapes.replayed has _Replay in its signature",
                    (
                        "shapes.py:89: {}Shapes.walked has Iterator in its signature, "
                        "another name in another part"
                    ),
                    "reader.py:21: {}Reader.sheet_rows has another signature in {}",
                    "{}.sheet_gone publishes a member its domain no longer provides",
                ),
                id="shapes",
            ),
            FlextInfraTestRunner.nodes.param(
                {"other.py": _HEIR},
                ("reader.py:12: {}Reader is extended by FlextSampleUtilitiesOther",),
                id="extended-part",
            ),
            FlextInfraTestRunner.nodes.param(
                {"sheet.py": _EAGER},
                (
                    "sheet.py:12: {}Reader is read while the subfacade loads",
                    "sheet.py:15: _sheet.{}Writer uses the domain package",
                ),
                id="eager-reads",
            ),
        ],
    )
    def test_a_refused_domain_keeps_its_form_while_the_others_convert(
        self,
        tmp_path: Path,
        capfd: pytest.CaptureFixture[str],
        extra: Mapping[str, str],
        reasons: tuple[str, ...],
    ) -> None:
        """One run warns about every refused member and converts the rest."""
        root, family = self._workspace(tmp_path, {**_NOTE, **extra})
        sheet, note = family / "sheet.py", family / "note.py"
        authored = sheet.read_text(encoding=c.DEFAULT_ENCODING)
        tm.that(self._apply(root), eq=True)
        warned = capfd.readouterr()
        stem = "FlextSampleUtilitiesSheet"
        tm.that(
            warned.out + warned.err,
            has=[reason.replace("{}", stem) for reason in reasons],
        )
        # No reader in this repository is no reason to refuse.
        tm.that(warned.out + warned.err, lacks="forgotten")
        tm.that(sheet.read_text(encoding=c.DEFAULT_ENCODING), eq=authored)
        tm.that(
            note.read_text(encoding=c.DEFAULT_ENCODING),
            has="        from flext_sample._utilities._note import ",
        )
        tm.that(self._apply(root), eq=False)


__all__: list[str] = ["TestsFlextInfraFacadeForwarders"]
