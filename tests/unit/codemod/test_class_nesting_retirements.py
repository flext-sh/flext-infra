"""Class nesting retires moved bindings without breaking what stays.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from collections.abc import MutableMapping
from typing import TYPE_CHECKING

from tests import FlextInfraTestRunner, c, tm, u
from tests.unit.codemod.class_nesting_owner_support import (
    TestsFlextInfraClassNestingSupport,
)

pytestmark = FlextInfraTestRunner.nodes.mark.slow

if TYPE_CHECKING:
    from pathlib import Path


class TestsFlextInfraClassNestingRetirements(TestsFlextInfraClassNestingSupport):
    """Retired imports, exports and namespace headers keep valid sources."""

    @FlextInfraTestRunner.nodes.mark.slow
    def test_generic_model_namespace_keeps_its_complete_header(
        self,
        tmp_path: Path,
    ) -> None:
        """A PEP 695 namespace is no pure payload: its header is never pruned."""
        root, package = u.Tests.create_lazy_init_workspace(tmp_path)
        family = (
            package / u.Infra.facade_family_declared_by(c.Infra.MODELS_PY).directory
        )
        tm.ok(u.Cli.ensure_dir(family))
        tm.ok(u.Cli.atomic_write_text_file(family / "__init__.py", ""))
        module = family / "release.py"
        source = (
            '"""Release models."""\n\n'
            "from __future__ import annotations\n\n"
            "from flext_core import m\n\n\n"
            "class Release[T](m.ArbitraryTypesModel):\n"
            '    """Release namespace."""\n\n'
            "    class Item(m.ArbitraryTypesModel):\n"
            '        """One release item."""\n\n'
            "        name: str\n\n\n"
            '__all__: list[str] = ["Release"]\n'
        )
        tm.ok(u.Cli.atomic_write_text_file(module, source))

        updated, _residue = self._plan(root, {module: source})

        emitted = updated.get(module.resolve(), source)
        compile(emitted, str(module), "exec")
        tm.that(emitted, has="class Release[T](m.ArbitraryTypesModel):")
        tm.that(emitted, lacks="class Release[T]:")

    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize(
        ("exports", "published"),
        [
            ('("operation", "Left")', "Left"),
            ('("Left", "operation")', "Left"),
            ('("operation",)', ""),
            ('["operation", "Left"]', "Left"),
            ('["Left", "operation"]', "Left"),
        ],
        ids=["tuple-first", "tuple-last", "tuple-single", "list-first", "list-last"],
    )
    def test_retired_export_keeps_the_sequence_shape(
        self, tmp_path: Path, exports: str, published: str
    ) -> None:
        """A retired ``__all__`` entry never turns the declaration into a string.

        ``from module import *`` reads every remaining entry as one name.
        """
        root, _package = u.Tests.create_lazy_init_workspace(tmp_path)
        source_root = root / c.Infra.DEFAULT_SRC_DIR / "left"
        tm.ok(u.Cli.ensure_dir(source_root))
        sources: MutableMapping[Path, str] = {
            source_root / "__init__.py": "",
            source_root / "shared.py": (
                "class Left:\n    pass\n\ndef compute() -> int:\n    return 11\n"
            ),
            source_root / "exports.py": (
                f"from .shared import compute as operation, Left\n__all__ = {exports}\n"
            ),
        }
        for path, text in sources.items():
            tm.ok(u.Cli.atomic_write_text_file(path, text))
        updated, residue = self._plan(root, sources)
        for path, text in updated.items():
            tm.ok(u.Cli.atomic_write_text_file(path, text))
        tm.that(
            u.Tests.run_lazy_init_probe(
                "import left.exports as exports\n"
                "namespace = {}\n"
                "exec('from left.exports import *', namespace)\n"
                "print(','.join(exports.__all__))\n"
                "print(sorted(name for name in namespace if name != '__builtins__'))",
                python_paths=(str(root / c.Infra.DEFAULT_SRC_DIR),),
                cwd=root,
            ),
            eq=[published, str([published] if published else [])],
        )
        tm.that(residue, eq={})

    @FlextInfraTestRunner.nodes.mark.slow
    def test_nested_retired_imports_leave_with_their_module_binding(
        self, tmp_path: Path
    ) -> None:
        """Imports below module level retire too, and their suites stay valid."""
        root, _package = u.Tests.create_lazy_init_workspace(tmp_path)
        source_root = root / c.Infra.DEFAULT_SRC_DIR
        package = source_root / "left"
        tm.ok(u.Cli.ensure_dir(package))
        sources: MutableMapping[Path, str] = {
            package / "__init__.py": "",
            package / "shared.py": (
                "class Left:\n    pass\n\ndef compute() -> int:\n    return 11\n"
            ),
            source_root / "reader.py": (
                "from typing import TYPE_CHECKING\n\n"
                "if TYPE_CHECKING:\n"
                "    from left.shared import compute\n\n\n"
                "class Reader:\n"
                "    @staticmethod\n"
                "    def run() -> int:\n"
                "        from left.shared import compute\n"
                "        return compute()\n\n"
                "    @staticmethod\n"
                "    def other() -> int:\n"
                "        from left.shared import Left as Origin, compute as operation\n"
                "        return operation() + len(Origin.__name__)\n\n"
                "    @staticmethod\n"
                "    def guarded() -> int:\n"
                "        if TYPE_CHECKING:\n"
                "            from left.shared import compute as checked\n"
                "        return 11\n"
            ),
        }
        for path, text in sources.items():
            tm.ok(u.Cli.atomic_write_text_file(path, text))
        updated, residue = self._plan(root, sources)
        reader = updated[source_root / "reader.py"]
        compile(reader, "reader.py", "exec")
        tm.that(reader, lacks="import compute")
        tm.that(reader, lacks="compute as")
        for path, text in updated.items():
            tm.ok(u.Cli.atomic_write_text_file(path, text))
        tm.that(
            u.Tests.run_lazy_init_probe(
                "from reader import Reader\n"
                "print(Reader.run(), Reader.other(), Reader.guarded())",
                python_paths=(str(source_root),),
                cwd=root,
            ),
            eq=["11 15 11"],
        )
        tm.that(residue, eq={})
