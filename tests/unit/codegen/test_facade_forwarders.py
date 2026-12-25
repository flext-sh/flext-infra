"""A subfacade imports its private domain inside each operation it publishes.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import sys
from typing import TYPE_CHECKING

from tests import (
    FlextInfraCodemodLoopPhaseFacadeComponents,
    FlextInfraRopeWorkspace,
    FlextInfraTestRunner,
    c,
    config,
    e,
    m,
    tm,
    u,
)

if TYPE_CHECKING:
    from collections.abc import Mapping
    from pathlib import Path

    from tests import t


pytestmark = FlextInfraTestRunner.nodes.mark.slow

_READER = (
    '"""Reader part."""\n\n'
    "from __future__ import annotations\n\n"
    "from contextlib import contextmanager\n"
    "from typing import TYPE_CHECKING, overload\n\n"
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
    "        yield name\n\n\n"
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
    "        print(amount)\n\n\n"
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
_AUTHORED = (
    '"""Sheet boundary."""\n\n'
    "from __future__ import annotations\n\n"
    "from functools import cache\n\n"
    "from flext_sample._utilities import _sheet\n"
    "from flext_sample._utilities._sheet import FlextSampleUtilitiesSheetReader\n\n\n"
    "class FlextSampleUtilitiesSheet:\n"
    '    """Sheet operations."""\n\n'
    "    @staticmethod\n"
    "    def read_once() -> str:\n"
    '        """Start with a decorated function."""\n\n'
    "        @cache\n"
    "        def once() -> str:\n"
    '            return FlextSampleUtilitiesSheetReader.sheet_read("a")\n\n'
    "        return once()\n\n"
    "    @staticmethod\n"
    "    def read_strictly(name: str) -> str:\n"
    '        """Read with a choice of its own."""\n'
    "        return FlextSampleUtilitiesSheetReader.sheet_read(name, strict=True)\n\n"
    "    @staticmethod\n"
    "    def write_loudly(name: str) -> str:\n"
    '        """Write through the module object."""\n'
    "        return _sheet.FlextSampleUtilitiesSheetWriter.sheet_write(name).upper()\n"
    + _ALL
)
_CONSUMER = (
    '"""Reader of the published operations."""\n\n'
    "from __future__ import annotations\n\n"
    "from flext_sample._utilities import FlextSampleUtilitiesSheet as Sheet\n\n"
    "USED = (\n"
    "    Sheet.sheet_read,\n"
    "    Sheet.sheet_rows,\n"
    "    Sheet.sheet_first,\n"
    "    Sheet.sheet_cell,\n"
    "    Sheet.sheet_open,\n"
    "    Sheet.sheet_write,\n"
    "    Sheet.sheet_send,\n"
    "    Sheet.sheet_log,\n"
    ")\n"
)
_READ = (
    "    @staticmethod\n"
    "    def sheet_read(name: str, /, *, strict: bool = False) -> str:\n"
    '        """Read one workbook."""\n'
    "        from flext_sample._utilities._sheet import FlextSampleUtilitiesSheetReader"
    "\n\n"
    "        return FlextSampleUtilitiesSheetReader.sheet_read(name, strict=strict)\n"
)
_SHAPES = (
    '"""One member of each shape a method cannot publish."""\n\n'
    "from __future__ import annotations\n\n"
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
    "        return part\n\n\n"
    '__all__: list[str] = ["FlextSampleUtilitiesSheetShapes"]\n'
)
_SHAPES_CONSUMER = (
    '"""Reader of every shape but the forgotten one."""\n\n'
    "from __future__ import annotations\n\n"
    "from flext_sample._utilities import FlextSampleUtilitiesSheet as Sheet\n\n"
    "USED = (\n"
    "    Sheet.MODE,\n    Sheet.Row,\n    Sheet.size,\n    Sheet.grow,\n"
    "    Sheet.label,\n    Sheet.parent,\n    Sheet.tagged,\n    Sheet.limited,\n"
    "    Sheet.preset,\n"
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
    def _workspace(
        tmp_path: Path, facade: str, extra: Mapping[str, str] | None = None
    ) -> tuple[Path, Path]:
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
            "sheet.py": facade,
            "../consumer.py": _CONSUMER,
            **(extra or {}),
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
    def published(
        cls, tmp_path_factory: t.Tests.TempPathFactory
    ) -> Mapping[str, tuple[Path, Path]]:
        """Run the phase once over each accepted subfacade, for every test.

        Returns:
            The repository root and the utility family by authored subfacade.

        """
        found = {
            facade: cls._workspace(tmp_path_factory.mktemp("published"), facade)
            for facade in (_INHERITED, _AUTHORED)
        }
        for root, _family in found.values():
            tm.that(cls._apply(root), eq=True)
        return found

    @staticmethod
    def test_inherited_operations_import_their_part_on_use(
        published: Mapping[str, tuple[Path, Path]],
    ) -> None:
        """Opening the subfacade loads no part and every call answers as before."""
        root, family = published[_INHERITED]
        facade = (family / "sheet.py").read_text(encoding=c.DEFAULT_ENCODING)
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
            "assert Sheet.sheet_log('a') is None\n",
            python_paths=(str(family.parent.parent),),
            cwd=root,
        )

    @FlextInfraTestRunner.nodes.mark.parametrize("facade", [_INHERITED, _AUTHORED])
    def test_a_second_run_writes_nothing(
        self, published: Mapping[str, tuple[Path, Path]], facade: str
    ) -> None:
        """The generated form is the fixed point of its own generator."""
        root, family = published[facade]
        text = (family / "sheet.py").read_text(encoding=c.DEFAULT_ENCODING)
        before = {path: path.stat().st_mtime_ns for path in root.rglob("*.py")}
        changed = self._apply(root)
        tm.that((family / "sheet.py").read_text(encoding=c.DEFAULT_ENCODING), eq=text)
        tm.that(changed, eq=False)
        tm.that(
            {path: path.stat().st_mtime_ns for path in root.rglob("*.py")}, eq=before
        )

    @staticmethod
    def test_an_authored_method_keeps_its_behavior_and_imports_on_use(
        published: Mapping[str, tuple[Path, Path]],
    ) -> None:
        """Only the import moves, by name even where a module object was read."""
        _root, family = published[_AUTHORED]
        facade = (family / "sheet.py").read_text(encoding=c.DEFAULT_ENCODING)
        tm.that(
            facade,
            has=[
                "sheet_read(name, strict=True)",
                (
                    '        """Start with a decorated function."""\n'
                    "        from flext_sample._utilities._sheet import "
                    "FlextSampleUtilitiesSheetReader\n\n        @cache\n"
                ),
                "return FlextSampleUtilitiesSheetWriter.sheet_write(name).upper()\n",
                _READ,
            ],
        )
        tm.that(facade, lacks=["import _sheet", "\nfrom flext_sample"])

    @FlextInfraTestRunner.nodes.mark.parametrize(
        ("extra", "reasons"),
        [
            FlextInfraTestRunner.nodes.param(
                {
                    "_sheet/shapes.py": _SHAPES,
                    "sheet.py": _INHERITED.replace(
                        "    FlextSampleUtilitiesSheetReader,\n",
                        "    FlextSampleUtilitiesSheetReader,\n"
                        "    FlextSampleUtilitiesSheetShapes,\n",
                    ).replace(
                        "    FlextSampleUtilitiesSheetWriter, ",
                        "    FlextSampleUtilitiesSheetWriter,"
                        " FlextSampleUtilitiesSheetShapes, ",
                    ),
                    "../shapes_consumer.py": _SHAPES_CONSUMER,
                },
                (
                    "shapes.py:13: {}Shapes.MODE is a class attribute",
                    "shapes.py:15: {}Shapes.Row is a nested class",
                    "shapes.py:19: {}Shapes.size is a property",
                    "shapes.py:23: {}Shapes.grow is an instance method",
                    "shapes.py:28: {}Shapes.label uses the class it is called on",
                    "shapes.py:33: {}Shapes.parent uses the class it is called on",
                    (
                        "shapes.py:38: {}Shapes.tagged reads sheet_name, "
                        "which {} overrides"
                    ),
                    "shapes.py:48: {}Shapes.limited has _LIMIT in its signature",
                    "shapes.py:53: {}Shapes.forgotten has no consumer",
                    "shapes.py:58: {}Shapes.preset has {}Reader in its signature",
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
    def test_a_member_no_method_can_publish_is_refused_before_any_write(
        self,
        tmp_path: Path,
        extra: Mapping[str, str],
        reasons: tuple[str, ...],
    ) -> None:
        """One refusal names every such member with its place and its reason."""
        root, _family = self._workspace(tmp_path, _INHERITED, extra)
        before = {path: path.read_bytes() for path in root.rglob("*.py")}
        with FlextInfraTestRunner.nodes.raises(e.OperationError) as refused:
            self._apply(root)
        stem = "FlextSampleUtilitiesSheet"
        tm.that(
            str(refused.value),
            has=[f"/{reason.replace('{}', stem)}" for reason in reasons],
        )
        tm.that({path: path.read_bytes() for path in root.rglob("*.py")}, eq=before)

    @staticmethod
    def test_the_import_recipe_keeps_only_an_import_of_the_own_domain(
        tmp_path: Path,
    ) -> None:
        """Any other import inside a method still moves to the module level."""
        _root, package = u.Tests.create_lazy_init_workspace(
            tmp_path, project_name="flext-sample", package_name="flext_sample"
        )
        body = (
            '"""Module."""\n\nfrom __future__ import annotations\n\n\n'
            "def read() -> object:\n"
            '    """Read."""\n'
            "    from {module} import Name\n\n"
            "    return Name\n"
        )
        own = "flext_sample._utilities._sheet"
        cases = {
            ("_utilities/sheet.py", own, True): True,
            ("_utilities/sheet.py", own, False): False,
            ("_utilities/sheet.py", "flext_sample._utilities._other", True): False,
            ("_utilities/sheet.py", "decimal", True): False,
            ("_utilities/_sheet/reader.py", own, True): False,
            ("_utilities/other.py", own, True): False,
            ("service.py", own, True): False,
        }
        kept = {}
        for name, module, generated in cases:
            header = f"{c.Infra.AUTOGEN_HEADER}\n" if generated else ""
            source = header + body.format(module=module)
            normalized = tm.ok(
                u.Infra.normalize_import_source(
                    project_root=package.parent.parent,
                    file_path=package / name,
                    source=source,
                )
            )
            kept[name, module, generated] = (
                f"    from {module} import Name\n" in normalized
            )
        tm.that(kept, eq=cases)

    @staticmethod
    def test_ruff_and_the_recipe_read_one_permission(tmp_path: Path) -> None:
        """The declared table lifts the rule for a subfacade and nothing else."""
        root, package = u.Tests.create_lazy_init_workspace(
            tmp_path, project_name="flext-sample", package_name="flext_sample"
        )
        rule = "import-outside-top-level"
        lifted = {
            "_utilities/sheet.py": True,
            "_utilities/_sheet/reader.py": False,
            f"_utilities/{c.Infra.INIT_PY}": False,
            "_models/sheet.py": False,
            "service.py": False,
        }
        for name in lifted:
            path = package / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(
                "def read() -> object:\n    import decimal\n\n    return decimal\n",
                encoding=c.DEFAULT_ENCODING,
            )
        reported = tm.ok(
            u.Cli.run(
                (sys.executable, "-m", "ruff", "check", "--preview", "--select", rule),
                m.Cli.RunRequest(check=False, cwd=root),
            )
        ).stdout
        tm.that({name: name not in reported for name in lifted}, eq=lifted)
        tm.that(
            {
                name: u.Infra.lint_rule_lifted(
                    config.Infra.tooling, package / name, rule
                )
                for name in lifted
            },
            eq=lifted,
        )


__all__: list[str] = ["TestsFlextInfraFacadeForwarders"]
