"""A private domain's facade inherits its parts instead of forwarding calls.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from typing import TYPE_CHECKING

import flext_infra
from flext_infra.codemod.loop import FlextInfraCodemodLoopPhaseFacadeComponents
from flext_infra.workspace import FlextInfraRopeWorkspace
from tests import c, tm, u

if TYPE_CHECKING:
    from pathlib import Path

    from tests import p

pytestmark = flext_infra.FlextInfraTestRunner.nodes.mark.slow

_READER = (
    '"""Reader part."""\n\n'
    "from __future__ import annotations\n\n\n"
    "class FlextSampleUtilitiesSheetReader:\n"
    '    """Read a sheet."""\n\n'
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
    '    """Write a sheet."""\n\n'
    "    @classmethod\n"
    "    def sheet_write(cls, name: str) -> str:\n"
    '        """Write one workbook."""\n'
    '        return "w" + FlextSampleUtilitiesSheetReader.read_workbook(name)\n\n\n'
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
    "        return FlextSampleUtilitiesSheetWriter.sheet_write(name)\n\n\n"
)


class TestsFlextInfraFacadeForwarders:
    """The facade codemod composes parts natively and drops pure forwarders."""

    @staticmethod
    def _workspace(tmp_path: Path, call: str) -> tuple[Path, Path]:
        """Create one package whose ``_sheet`` domain is reached by forwarders.

        Returns:
            The repository root and its utility family directory.

        """
        root, package = u.Tests.create_lazy_init_workspace(
            tmp_path, project_name="flext-sample", package_name="flext_sample"
        )
        family = package / "_utilities"
        sources = {
            family / "_sheet" / "reader.py": _READER,
            family / "_sheet" / "writer.py": _WRITER,
            family / "_sheet" / c.Infra.INIT_PY: '"""Sheet parts."""\n',
            family / c.Infra.INIT_PY: '"""Utility family."""\n',
            family / "sheet.py": (
                _IMPORTS
                + "class FlextSampleUtilitiesSheet:\n"
                + '    """Sheet operations."""\n\n'
                + _READ.format(call=call)
                + _WRITE
                + '__all__: list[str] = ["FlextSampleUtilitiesSheet"]\n'
            ),
        }
        for path, source in sources.items():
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
        tm.that(facade, lacks=["def ", "TYPE_CHECKING"])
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
            "assert not hasattr(Sheet, 'read_workbook')\n",
            cwd=root,
        )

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


__all__: list[str] = ["TestsFlextInfraFacadeForwarders"]
