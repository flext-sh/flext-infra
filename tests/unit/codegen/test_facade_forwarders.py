"""A private domain's facade inherits its parts instead of forwarding calls.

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

_PLAIN = ("(name: str", "(name: str")
_RESULT = "class Result:\n    OK = 1\n\n\n"
_TYPES = "from pathlib import Path\nfrom typing import Annotated, Literal\n\n\n"
_READER = (
    '"""Reader part."""\n\n'
    "from __future__ import annotations\n\n\n"
    "class FlextSampleUtilitiesSheetReader:\n"
    '    """Read a sheet; here read_workbook is only a word."""\n\n'
    '    MODES = tuple("read_workbook" for sheet_read in ("text",))\n\n'
    "    @staticmethod\n"
    "    def read_workbook(name: str, *, strict: bool = False) -> str:\n"
    '        """Read one workbook."""\n'
    '        return f"{name}:{strict}"\n\n\n'
    '__all__: list[str] = ["FlextSampleUtilitiesSheetReader"]\n'
)
_WRITER = (
    '"""Writer part."""\n\n'
    "from __future__ import annotations\n\n"
    "from flext_sample._utilities._sheet import FlextSampleUtilitiesSheetReader\n\n\n"
    "class FlextSampleUtilitiesSheetWriter:\n"
    '    """Write after ``FlextSampleUtilitiesSheetReader.read_workbook``."""\n\n'
    "    @classmethod\n"
    "    def sheet_write(cls, name: str) -> str:\n"
    '        """Write one workbook."""\n'
    '        return "w" + FlextSampleUtilitiesSheetReader.read_workbook(name)\n\n'
    "    @staticmethod\n"
    "    def log(amount: object) -> None:\n"
    '        """Log one amount."""\n'
    "        print(amount)\n\n\n"
    '__all__: list[str] = ["FlextSampleUtilitiesSheetWriter"]\n'
)
_IMPORTS = (
    '"""Sheet boundary."""\n\n'
    "from __future__ import annotations\n\n"
    "from typing import TYPE_CHECKING\n\n"
    "from flext_sample._utilities._sheet import (\n"
    "    FlextSampleUtilitiesSheetReader,\n"
    "    FlextSampleUtilitiesSheetWriter,\n"
    ")\n\n"
    "if TYPE_CHECKING:\n"
    "    import decimal\n"
    "    from collections.abc import Sequence\n\n\n"
)
_READ = (
    "    @staticmethod\n"
    "    def sheet_read(name: str, *, strict: bool = False) -> str:\n"
    '        """Read through the part."""\n'
    "        return FlextSampleUtilitiesSheetReader.read_workbook({call})\n\n"
)
_WRITE = (
    "    @staticmethod\n"
    "    def sheet_write(name: Sequence[str]) -> str:\n"
    '        """Write through the part."""\n'
    "        return FlextSampleUtilitiesSheetWriter.sheet_write(name)\n\n"
    "    # This comment explains the forwarder.\n"
    "    @staticmethod\n"
    "    def sheet_log(amount: decimal.Decimal) -> None:\n"
    '        """Log through the part."""\n'
    "        FlextSampleUtilitiesSheetWriter.log(amount)\n\n\n"
)
_OWN_BEHAVIOR = (
    '"""Sheet boundary."""\n\n'
    "from __future__ import annotations\n\n"
    "import typing\n"
    "from functools import cache\n"
    "from typing import overload\n\n"
    "from flext_sample._utilities._sheet import (\n"
    "    FlextSampleUtilitiesSheetPart as Part,\n"
    "    FlextSampleUtilitiesSheetReader as Reader,\n"
    ")\n\n"
    "if typing.TYPE_CHECKING:\n"
    "    from collections.abc import Sequence\n\n"
    "_LIMIT = 99\n\n\n"
    "class FlextSampleUtilitiesSheet:\n"
    '    """Sheet operations\u2028kept on their own lines."""\n\n'
    '    HELP = """\n    # first\n    # last"""\n'
    "    @staticmethod\n"
    "    def sheet_read(name: Sequence[str], *, strict: bool = False) -> str:\n"
    '        """Forward and nothing else."""\n'
    "        return Reader.read_workbook(name, strict=strict)\n\n"
    "    @staticmethod\n"
    "    @cache\n"
    "    def cached(name: str) -> list[str]:\n"
    '        """Keep one list."""\n'
    "        return Part.listed(name)\n\n"
    "    @staticmethod\n"
    "    async def awaited(name: str) -> list[str]:\n"
    '        """Return a coroutine."""\n'
    "        return Part.listed(name)\n\n"
    "    @overload\n"
    "    @staticmethod\n"
    "    def typed(name: str) -> list[str]: ...\n"
    "    @overload\n"
    "    @staticmethod\n"
    "    def typed(name: bytes) -> list[str]: ...\n"
    "    @staticmethod\n"
    "    def typed(name: str) -> list[str]:\n"
    '        """Implement both signatures."""\n'
    "        return Part.listed(name)\n\n"
    "    @staticmethod\n"
    "    def limited(limit: int = _LIMIT) -> int:\n"
    '        """Default to the limit of this module."""\n'
    "        return Part.limited(limit)\n\n"
    "    @staticmethod\n"
    "    def tag() -> str:\n"
    '        """Shadow a member that a class method of the part reads."""\n'
    '        return "facade"\n\n'
    "    @staticmethod\n"
    "    def tagged() -> str:\n"
    '        """Read the tag of the part."""\n'
    "        return Part.tagged()\n\n"
    "    @staticmethod\n"
    "    def named() -> str:\n"
    '        """Name the class of the part."""\n'
    "        return Part.named()\n\n"
    "    @staticmethod\n"
    "    def counted() -> int:\n"
    '        """Count on the class of the part."""\n'
    "        return Part.counted()\n\n"
    "    @staticmethod\n"
    "    def labelled() -> str:\n"
    '        """Read the label of the part, whatever a composer declares."""\n'
    "        return Part.labelled()\n\n"
    "    @staticmethod\n"
    "    def noted() -> str:\n"
    '        """Read the note of the part, whatever an extension declares."""\n'
    "        return Part.noted()\n\n"
    "    @staticmethod\n"
    "    def discarded(name: str) -> None:\n"
    '        """Return nothing although the part returns a list."""\n'
    "        Part.listed(name)\n\n"
    "    @staticmethod\n"
    "    def opened() -> str:\n"
    '        """Take a name another forwarder frees first."""\n'
    "        return Part.first()\n\n"
    "    @staticmethod\n"
    "    def closed() -> str:\n"
    '        """Free the name the previous forwarder needs."""\n'
    "        return Part.opened()\n\n"
    "    @staticmethod\n"
    "    def aliased(name: str, *, strict: bool = False) -> str:\n"
    '        """Call through a second name of another part\'s method."""\n'
    "        return Part.alias(name, strict=strict)\n\n"
    "    @staticmethod\n"
    "    def overridden() -> str:\n"
    '        """Choose the part over the class that extends it."""\n'
    "        return Part.chosen()\n\n"
    "    @staticmethod\n"
    "    def shared() -> str:\n"
    '        """Forward to a method declared outside the domain."""\n'
    "        return Part.common()\n\n\n"
    '__all__: list[str] = ["FlextSampleUtilitiesSheet"]\n'
)
_PART = (
    '"""Part with one method for each behavior."""\n\n'
    "from __future__ import annotations\n\n"
    "from flext_sample._utilities import FlextSampleUtilitiesCommon\n"
    "from flext_sample._utilities._sheet import FlextSampleUtilitiesSheetReader\n\n"
    "_LIMIT = 1\n\n\n"
    "class FlextSampleUtilitiesSheetPart(FlextSampleUtilitiesCommon):\n"
    '    """Part."""\n\n'
    "    @staticmethod\n"
    "    def listed(name: str) -> list[str]:\n"
    '        """List the name."""\n'
    "        return [name]\n\n"
    "    @staticmethod\n"
    "    def limited(limit: int = _LIMIT) -> int:\n"
    '        """Return the limit."""\n'
    "        return limit\n\n"
    "    @staticmethod\n"
    "    def tag() -> str:\n"
    '        """Tag."""\n'
    '        return "part"\n\n'
    "    @classmethod\n"
    "    def tagged(cls) -> str:\n"
    '        """Read the tag through the class."""\n'
    "        return cls.tag()\n\n"
    "    @classmethod\n"
    "    def named(cls) -> str:\n"
    '        """Read the name through another class method."""\n'
    "        return cls.identity()\n\n"
    "    @classmethod\n"
    "    def identity(cls) -> str:\n"
    '        """Name this class."""\n'
    "        return cls.__name__\n\n"
    "    alias = FlextSampleUtilitiesSheetReader.read_workbook\n"
    '    _LABEL = "part"\n'
    '    _NOTE = "note"\n\n'
    "    @classmethod\n"
    "    def noted(cls) -> str:\n"
    '        """Read the note through the class."""\n'
    "        return cls._NOTE\n\n"
    "    @classmethod\n"
    "    def labelled(cls) -> str:\n"
    '        """Read the label through the class."""\n'
    "        return cls._LABEL\n\n"
    "    @staticmethod\n"
    "    def first() -> str:\n"
    '        """Open."""\n'
    '        return "first"\n\n'
    "    @staticmethod\n"
    "    def opened() -> str:\n"
    '        """Close."""\n'
    '        return "opened"\n\n'
    "    total = 0\n\n"
    "    @classmethod\n"
    "    def counted(cls) -> int:\n"
    '        """Count on this class."""\n'
    "        cls.total += 1\n"
    "        return cls.total\n\n"
    "    @staticmethod\n"
    "    def chosen() -> str:\n"
    '        """Choose."""\n'
    '        return "part"\n\n\n'
    '__all__: list[str] = ["FlextSampleUtilitiesSheetPart"]\n'
)
_EXTENSION = (
    '"""{doc}"""\n\n'
    "from __future__ import annotations\n\n"
    "from flext_sample._utilities._sheet import FlextSampleUtilitiesSheet{base}\n\n\n"
    "class FlextSampleUtilitiesSheetExtension(FlextSampleUtilitiesSheet{base}):\n"
    '    """Extension."""\n\n'
    "    @staticmethod\n"
    "    def {name}() -> str:\n"
    '        """Own operation."""\n'
    '        return "extension"\n\n\n'
    '__all__: list[str] = ["FlextSampleUtilitiesSheetExtension"]\n'
)
_COMMON = (
    '"""Common owner."""\n\n'
    "from __future__ import annotations\n\n\n"
    "class FlextSampleUtilitiesCommon:\n"
    '    """Common."""\n\n'
    "    @staticmethod\n"
    "    def common() -> str:\n"
    '        """Serve every domain."""\n'
    '        return "common"\n\n\n'
    '__all__: list[str] = ["FlextSampleUtilitiesCommon"]\n'
)
_ALPHA = (
    '"""Another domain."""\n\n'
    "from __future__ import annotations\n\n\n"
    "class FlextSampleUtilitiesAlpha:\n"
    '    """Alpha."""\n\n'
    '    _LABEL = "alpha"\n\n\n'
    '__all__: list[str] = ["FlextSampleUtilitiesAlpha"]\n'
)
_ROOT = (
    '"""Utility facade."""\n\n'
    "from __future__ import annotations\n\n"
    "from flext_sample._utilities import (\n"
    "    FlextSampleUtilitiesAlpha,\n"
    "    FlextSampleUtilitiesSheet,\n"
    ")\n\n\n"
    "class FlextSampleUtilities(\n"
    "    FlextSampleUtilitiesAlpha, FlextSampleUtilitiesSheet\n"
    "):\n"
    '    """Compose every domain."""\n\n\n'
    '__all__: list[str] = ["FlextSampleUtilities"]\n'
)
_EXTRA = (
    '"""Extension of the utility facade."""\n\n'
    "from __future__ import annotations\n\n"
    "from flext_sample.names import Base\n\n\n"
    "class Extra(Base):\n"
    '    """Extend the alias."""\n\n'
    '    _NOTE = "extra"\n\n\n'
    '__all__: list[str] = ["Extra"]\n'
)
_NAMES = (
    '"""Another name of the utility facade."""\n\n'
    "from __future__ import annotations\n\n"
    "from flext_sample.utilities import FlextSampleUtilities as Base\n\n"
    '__all__: list[str] = ["Base"]\n'
)
_USER = (
    '"""Another reader."""\n\n'
    "from __future__ import annotations\n\n"
    "from typing import Protocol\n\n"
    "from flext_sample._utilities._sheet import FlextSampleUtilitiesSheetReader\n\n\n"
    "class FlextSampleUtilitiesSheetReadable(Protocol):\n"
    '    """Structural contract."""\n\n'
    "    def {declared}(self, name: str) -> str:\n"
    '        """Read one workbook."""\n'
    "        ...\n\n\n"
    "class FlextSampleUtilitiesSheetUser:\n"
    '    """User."""\n\n'
    "    @staticmethod\n"
    "    def use(part: {annotation}) -> str:\n"
    '        """Read through a class Rope does not resolve."""\n'
    "        return {call}\n\n\n"
    "__all__: list[str] = [\n"
    '    "FlextSampleUtilitiesSheetReadable",\n'
    '    "FlextSampleUtilitiesSheetUser",\n'
    "]\n"
)
_NESTED = (
    '"""Nested extension."""\n\n'
    "from __future__ import annotations\n\n"
    "from flext_sample._utilities._sheet import FlextSampleUtilitiesSheetReader\n\n\n"
    "class FlextSampleUtilitiesSheetHolder:\n"
    '    """Holder."""\n\n'
    "    class Inner(FlextSampleUtilitiesSheetReader):\n"
    '        """Extension that already has the name."""\n\n'
    "        @classmethod\n"
    "        def sheet_read(cls, name: str) -> str:\n"
    '            """Read on its own terms."""\n'
    "            return cls.read_workbook(name)\n\n\n"
    '__all__: list[str] = ["FlextSampleUtilitiesSheetHolder"]\n'
)


class TestsFlextInfraFacadeForwarders:
    """The facade codemod composes parts natively and drops pure forwarders."""

    @staticmethod
    def _workspace(
        tmp_path: Path, call: str, extra: Mapping[str, str] | None = None
    ) -> tuple[Path, Path]:
        """Create one package whose ``_sheet`` domain is reached by forwarders.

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
            "sheet.py": (
                _IMPORTS
                + "class FlextSampleUtilitiesSheet:\n"
                + '    """Sheet operations."""\n\n'
                + _READ.format(call=call)
                + _WRITE
                + '__all__: list[str] = ["FlextSampleUtilitiesSheet"]\n'
            ),
            **(extra or {}),
        }
        for name, source in sources.items():
            path = family / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(source, encoding=c.DEFAULT_ENCODING)
        return root, family

    def test_forwarded_operations_are_inherited_from_their_parts(
        self, tmp_path: Path, native_consumer: p.Tests.NativeConsumer
    ) -> None:
        """Every operation keeps its public name and result, now by MRO."""
        root, family = self._workspace(tmp_path, "name, strict=strict")
        with FlextInfraRopeWorkspace.open_workspace(root) as rope:
            tm.ok(FlextInfraCodemodLoopPhaseFacadeComponents.apply(root, rope))
        facade = (family / "sheet.py").read_text(encoding=c.DEFAULT_ENCODING)
        tm.that(facade, lacks=["def ", "TYPE_CHECKING", "explains the forwarder"])
        native_consumer(
            f"sys.path.insert(0, {str(family.parent.parent)!r})\n"
            "from flext_sample._utilities import FlextSampleUtilitiesSheet as Sheet\n"
            "from flext_sample._utilities._sheet import (\n"
            "    FlextSampleUtilitiesSheetReader as Reader,\n"
            "    FlextSampleUtilitiesSheetWriter as Writer,\n"
            ")\n"
            "assert issubclass(Sheet, Reader) and issubclass(Sheet, Writer)\n"
            "assert Sheet.sheet_read is Reader.sheet_read\n"
            "assert Sheet.sheet_read('a', strict=True) == 'a:True'\n"
            "assert Sheet.sheet_write('a') == 'wa:False'\n"
            "assert not hasattr(Sheet, 'read_workbook')\n"
            "assert Sheet.sheet_log('a') is None\n"
            "assert 'SheetReader.sheet_read' in Writer.__doc__\n"
            "assert 'read_workbook is only a word' in Reader.__doc__\n"
            "assert Reader.MODES == ('read_workbook',)\n",
            cwd=root,
        )

    def test_a_method_that_declares_another_result_stays_authored(
        self, tmp_path: Path
    ) -> None:
        """Callers keep the promised result type; a second run changes nothing."""
        root, family = self._workspace(
            tmp_path,
            "name, strict=strict",
            {"_sheet/reader.py": _READER.replace("-> str:", "-> object:")},
        )
        with FlextInfraRopeWorkspace.open_workspace(root) as rope:
            tm.ok(FlextInfraCodemodLoopPhaseFacadeComponents.apply(root, rope))
        facade = (family / "sheet.py").read_text(encoding=c.DEFAULT_ENCODING)
        tm.that(
            facade, has="def sheet_read(name: str, *, strict: bool = False) -> str:"
        )
        tm.that(facade, lacks="def sheet_write")
        converted = {path: path.read_bytes() for path in root.rglob("*.py")}
        with FlextInfraRopeWorkspace.open_workspace(root) as rope:
            tm.that(
                tm.ok(FlextInfraCodemodLoopPhaseFacadeComponents.apply(root, rope)),
                eq=False,
            )
        tm.that({path: path.read_bytes() for path in root.rglob("*.py")}, eq=converted)

    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        ("signatures", "results", "declaration", "inherited"),
        [
            (("[T: str](name: T", "[T: str](name: T"), ("T", "T"), "", True),
            (("[T](name: list[T]", "[T](name: T"), ("T", "T"), "", False),
            (("[T](name: type[T]", "[T](name: type[object]"), ("T", "T"), "", False),
            (_PLAIN, ('"Result"', '"Result"'), _RESULT, False),
            (_PLAIN, ('list["Result"]', 'list["Result"]'), _RESULT, False),
            (_PLAIN, ('"Path"', "Path"), _TYPES, True),
            (_PLAIN, ('Literal["a b"]', 'Literal["a b"]'), _TYPES, True),
            (
                _PLAIN,
                ("Literal[Result.OK]", "Literal[Result.OK]"),
                _TYPES + _RESULT,
                False,
            ),
            (
                _PLAIN,
                ('Annotated["Path", "a b"]', 'Annotated[Path, "a b"]'),
                _TYPES,
                True,
            ),
        ],
        ids=[
            "type-parameter",
            "type-parameter-bound-by-another-argument",
            "type-parameter-unbound-in-the-part",
            "quoted",
            "nested-quoted",
            "quoted-by-one-side",
            "literal",
            "literal-of-another-enum",
            "annotated-metadata",
        ],
    )
    def test_a_result_is_compared_by_the_types_it_names(
        self,
        tmp_path: Path,
        signatures: tuple[str, str],
        results: tuple[str, str],
        declaration: str,
        *,
        inherited: bool,
    ) -> None:
        """Only the same type, read where each side declares it, is inherited."""

        def spelled(source: str, method: str, side: int) -> str:
            return (
                source
                .replace(f"{method}(name: str", f"{method}{signatures[side]}")
                .replace(" = False) -> str:", f" = False) -> {results[side]}:")
                .replace("class FlextSample", f"{declaration}class FlextSample", 1)
            )

        root, family = self._workspace(
            tmp_path,
            "name, strict=strict",
            {"_sheet/reader.py": spelled(_READER, "read_workbook", 1)},
        )
        sheet = family / "sheet.py"
        sheet.write_text(
            spelled(sheet.read_text(encoding=c.DEFAULT_ENCODING), "sheet_read", 0),
            encoding=c.DEFAULT_ENCODING,
        )
        with FlextInfraRopeWorkspace.open_workspace(root) as rope:
            tm.ok(FlextInfraCodemodLoopPhaseFacadeComponents.apply(root, rope))
        facade = sheet.read_text(encoding=c.DEFAULT_ENCODING)
        tm.that("def sheet_read" not in facade, eq=inherited)

    def test_a_method_that_changes_the_call_stays_authored(
        self, tmp_path: Path
    ) -> None:
        """A method that fixes an argument has behavior and is not a forwarder."""
        root, family = self._workspace(tmp_path, "name, strict=True")
        with FlextInfraRopeWorkspace.open_workspace(root) as rope:
            tm.ok(FlextInfraCodemodLoopPhaseFacadeComponents.apply(root, rope))
        facade = (family / "sheet.py").read_text(encoding=c.DEFAULT_ENCODING)
        tm.that(facade, has="read_workbook(name, strict=True)")
        tm.that(facade, lacks="def sheet_write")
        reader = (family / "_sheet" / "reader.py").read_text(
            encoding=c.DEFAULT_ENCODING
        )
        tm.that(reader, has="def read_workbook")

    def test_a_method_that_inheritance_would_change_stays_authored(
        self, tmp_path: Path, native_consumer: p.Tests.NativeConsumer
    ) -> None:
        """Only the exact forwarder retires; every other result is unchanged."""
        root, family = self._workspace(
            tmp_path,
            "name",
            {
                "../utilities.py": _ROOT,
                "../extra.py": _EXTRA,
                "../names.py": _NAMES,
                "alpha.py": _ALPHA,
                "common.py": _COMMON,
                "sheet.py": _OWN_BEHAVIOR,
                "_sheet/part.py": _PART,
                "_sheet/extension.py": _EXTENSION.format(
                    doc="Override.", base="Part", name="chosen"
                ),
            },
        )
        with FlextInfraRopeWorkspace.open_workspace(root) as rope:
            tm.ok(FlextInfraCodemodLoopPhaseFacadeComponents.apply(root, rope))
        facade = (family / "sheet.py").read_text(encoding=c.DEFAULT_ENCODING)
        tm.that(
            facade, lacks=["def sheet_read", "def opened", "def closed", "Sequence"]
        )
        tm.that(facade, has="def aliased")
        native_consumer(
            f"sys.path.insert(0, {str(family.parent.parent)!r})\n"
            "import asyncio\n"
            "from flext_sample._utilities import FlextSampleUtilitiesCommon as Common\n"
            "from flext_sample._utilities import FlextSampleUtilitiesSheet as Sheet\n"
            "from flext_sample._utilities._sheet import (\n"
            "    FlextSampleUtilitiesSheetPart as Part,\n"
            ")\n"
            "from flext_sample.utilities import FlextSampleUtilities as Root\n"
            "assert Sheet.sheet_read('a', strict=True) == 'a:True'\n"
            "from flext_sample.extra import Extra\n"
            "assert Sheet.HELP.split() == ['#', 'first', '#', 'last']\n"
            "assert {k.labelled() for k in (Sheet, Root, Extra)} == {'part'}\n"
            "assert {k.noted() for k in (Sheet, Root, Extra)} == {'note'}\n"
            "assert Sheet.discarded('a') is None\n"
            "assert (Sheet.opened(), Sheet.closed()) == ('first', 'opened')\n"
            "assert Sheet.aliased('a') == 'a:False'\n"
            "assert Sheet.cached('a') is Sheet.cached('a')\n"
            "assert asyncio.run(Sheet.awaited('a')) == ['a']\n"
            "assert Sheet.typed('a') == ['a']\n"
            "assert Sheet.limited() == 99\n"
            "assert (Sheet.tag(), Sheet.tagged()) == ('facade', 'part')\n"
            "assert Sheet.named() == Part.__name__\n"
            "assert (Sheet.counted(), Part.counted(), Part.total) == (1, 2, 2)\n"
            "assert Sheet.overridden() == 'part'\n"
            "assert Sheet.shared() == Common.common() == 'common'\n",
            cwd=root,
        )

    @flext_infra.FlextInfraTestRunner.nodes.mark.parametrize(
        ("extra", "reason"),
        [
            flext_infra.FlextInfraTestRunner.nodes.param(
                {
                    "_sheet/extension.py": _EXTENSION.format(
                        doc="Same name.", base="Reader", name="sheet_read"
                    )
                },
                "FlextSampleUtilitiesSheetExtension already declares it",
                id="name-taken",
            ),
            flext_infra.FlextInfraTestRunner.nodes.param(
                {
                    "sheet.py": _IMPORTS
                    + "class FlextSampleUtilitiesSheet:\n"
                    + '    """Sheet operations."""\n\n'
                    + _READ.format(call="name, strict=strict")
                    + _READ.format(call="name, strict=strict").replace(
                        "sheet_read", "sheet_open"
                    )
                    + "\n"
                    + '__all__: list[str] = ["FlextSampleUtilitiesSheet"]\n'
                },
                "FlextSampleUtilitiesSheet also publishes it as sheet_open",
                id="two-names",
            ),
            flext_infra.FlextInfraTestRunner.nodes.param(
                {
                    "sheet.py": _IMPORTS
                    + "class FlextSampleUtilitiesSheet(\n"
                    + "    FlextSampleUtilitiesSheetReader,\n"
                    + "    FlextSampleUtilitiesSheetWriter,\n"
                    + "):\n"
                    + '    """Sheet operations."""\n\n'
                    + _READ.format(call="name, strict=strict")
                    + "\n"
                    + '__all__: list[str] = ["FlextSampleUtilitiesSheet"]\n'
                },
                "FlextSampleUtilitiesSheet also publishes it as read_workbook",
                id="inherited-name",
            ),
            flext_infra.FlextInfraTestRunner.nodes.param(
                {
                    "sheet.py": _IMPORTS
                    + "class FlextSampleUtilitiesSheet(\n"
                    + "    FlextSampleUtilitiesSheetReader\n"
                    + "):\n"
                    + '    """Sheet operations."""\n\n'
                    + _READ.format(call="name, strict=strict")
                    + _READ.format(call="name").replace("sheet_read", "read_workbook")
                    + "\n"
                    + '__all__: list[str] = ["FlextSampleUtilitiesSheet"]\n'
                },
                "FlextSampleUtilitiesSheet itself declares read_workbook",
                id="own-override",
            ),
            flext_infra.FlextInfraTestRunner.nodes.param(
                {
                    "_sheet/reader.py": _READER.replace("read_workbook", "_read"),
                    "sheet.py": _IMPORTS
                    + "class FlextSampleUtilitiesSheet(\n"
                    + "    FlextSampleUtilitiesSheetReader\n"
                    + "):\n"
                    + '    """Sheet operations."""\n\n'
                    + _READ.format(call="name, strict=strict").replace(
                        ".read_workbook", "._read"
                    )
                    + "\n"
                    + '__all__: list[str] = ["FlextSampleUtilitiesSheet"]\n',
                    "../utilities.py": _ROOT.replace(
                        '    """Compose every domain."""\n',
                        '    """Compose every domain."""\n\n'
                        + _READ.format(call="name").replace("sheet_read", "_read"),
                    ),
                    "alpha.py": _ALPHA,
                },
                "FlextSampleUtilities itself declares _read",
                id="root-override",
            ),
            flext_infra.FlextInfraTestRunner.nodes.param(
                {
                    "_sheet/reader.py": _READER.replace(
                        "    MODES = ", "    KIND: sheet_read\n    MODES = "
                    )
                },
                "the body of FlextSampleUtilitiesSheetReader reads that name",
                id="captured-name",
            ),
            flext_infra.FlextInfraTestRunner.nodes.param(
                {"_sheet/holder.py": _NESTED},
                "Inner already declares it",
                id="nested-name-taken",
            ),
            flext_infra.FlextInfraTestRunner.nodes.param(
                {
                    "other.py": _EXTENSION.format(
                        doc="Other domain.", base="Reader", name="other"
                    )
                },
                "FlextSampleUtilitiesSheetExtension also publishes it as read_workbook",
                id="another-publisher",
            ),
            flext_infra.FlextInfraTestRunner.nodes.param(
                {
                    "_sheet/user.py": _USER.format(
                        declared="unrelated",
                        annotation="type[FlextSampleUtilitiesSheetReader]",
                        call='part.read_workbook("a")',
                    )
                },
                r"BLOCKED-ON-ROPE-CAPABILITY: unresolved receiver at \S+user\.py:24",
                id="unresolved-receiver",
            ),
            flext_infra.FlextInfraTestRunner.nodes.param(
                {
                    "_sheet/user.py": _USER.format(
                        declared="read_workbook",
                        annotation="FlextSampleUtilitiesSheetReadable",
                        call='part.read_workbook("a")',
                    )
                },
                r"Readable declares it structurally at \S+user\.py:10",
                id="structural-receiver",
            ),
            *(
                flext_infra.FlextInfraTestRunner.nodes.param(
                    {
                        "_sheet/user.py": _USER.format(
                            declared="unrelated", annotation="type", call=call
                        )
                    },
                    r"dynamic access at \S+user\.py:24",
                    id=name,
                )
                for name, call in (
                    (
                        "dynamic-part",
                        (
                            "getattr(FlextSampleUtilitiesSheetReader,"
                            ' "read_workbook")("a")'
                        ),
                    ),
                    ("dynamic-type", 'getattr(part, "read_workbook")("a")'),
                    (
                        "dynamic-helper",
                        (
                            "patch.object(FlextSampleUtilitiesSheetReader,"
                            ' "read_workbook")'
                        ),
                    ),
                    ("dynamic-argument", 'patch.object(part, "read_workbook")'),
                    ("dynamic-unknown-receiver", 'part.call("read_workbook")'),
                    (
                        "dynamic-receiver",
                        'FlextSampleUtilitiesSheetReader.call("read_workbook")',
                    ),
                    ("dynamic-reader", 'attrgetter("read_workbook")(part)("a")'),
                )
            ),
        ],
    )
    def test_a_name_the_part_cannot_take_is_refused(
        self, tmp_path: Path, extra: Mapping[str, str], reason: str
    ) -> None:
        """The refusal names the conflict and publishes nothing."""
        root, family = self._workspace(tmp_path, "name, strict=strict", extra)
        before = {path: path.read_bytes() for path in family.rglob("*.py")}
        with (
            FlextInfraRopeWorkspace.open_workspace(root) as rope,
            flext_infra.FlextInfraTestRunner.nodes.raises(
                e.OperationError, match=reason
            ),
        ):
            FlextInfraCodemodLoopPhaseFacadeComponents.apply(root, rope)
        tm.that({path: path.read_bytes() for path in family.rglob("*.py")}, eq=before)


__all__: list[str] = ["TestsFlextInfraFacadeForwarders"]
