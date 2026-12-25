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

    def _retire_compute(
        self, tmp_path: Path, reader: str, *, helpers: str = ""
    ) -> tuple[str, Path, Path]:
        """Plan the nesting that retires ``compute`` from one reader module.

        Returns:
            The planned reader, its source root and the workspace root.

        """
        root, _package = u.Tests.create_lazy_init_workspace(tmp_path)
        source_root = root / c.Infra.DEFAULT_SRC_DIR
        package = source_root / "left"
        tm.ok(u.Cli.ensure_dir(package))
        sources: MutableMapping[Path, str] = {
            package / "__init__.py": "",
            package / "shared.py": (
                "class Left:\n    pass\n\ndef compute() -> int:\n    return 11\n"
                + helpers
            ),
            source_root / "reader.py": reader,
        }
        for path, text in sources.items():
            tm.ok(u.Cli.atomic_write_text_file(path, text))
        updated, residue = self._plan(root, sources)
        tm.that(residue, eq={})
        planned = updated[source_root / "reader.py"]
        compile(planned, "reader.py", "exec")
        return planned, source_root, root

    @FlextInfraTestRunner.nodes.mark.slow
    def test_retired_alias_keeps_the_comment_of_the_alias_that_stays(
        self, tmp_path: Path
    ) -> None:
        """Only the retired alias and its separator leave; kept comments stay."""
        planned, _source_root, _root = self._retire_compute(
            tmp_path,
            "from left.shared import (\n"
            "    Left,  # the origin stays\n"
            "    compute as operation,  # the operation leaves\n"
            ")\n\n\n"
            "class Reader:\n"
            "    @staticmethod\n"
            "    def run() -> int:\n"
            "        return operation() + len(Left.__name__)\n",
        )
        tm.that(planned, has="    Left,  # the origin stays\n)")
        tm.that(planned, lacks="compute as")
        tm.that(planned, lacks="the operation leaves")

    @FlextInfraTestRunner.nodes.mark.slow
    def test_retired_alias_after_a_backslash_continuation_keeps_valid_syntax(
        self, tmp_path: Path
    ) -> None:
        """Without parentheses only the retired name and its separator leave."""
        planned, _source_root, _root = self._retire_compute(
            tmp_path,
            "from left.shared import Left, \\\n"
            "    compute as operation\n"
            "import sys\n\n\n"
            "class Reader:\n"
            "    @staticmethod\n"
            "    def run() -> int:\n"
            "        return operation() + len(Left.__name__) + len(sys.argv)\n",
        )
        tm.that(planned, has="from left.shared import Left\nimport sys\n")

    @FlextInfraTestRunner.nodes.mark.slow
    def test_retired_alias_keeps_the_comment_lines_that_follow_it(
        self, tmp_path: Path
    ) -> None:
        """A retired alias takes its own line comment, never the next ones."""
        planned, _source_root, _root = self._retire_compute(
            tmp_path,
            "from left.shared import (\n"
            "    compute as operation,  # goes\n"
            "    # about Left\n"
            "    Left,  # stays\n"
            ")\n\n\n"
            "class Reader:\n"
            "    @staticmethod\n"
            "    def run() -> int:\n"
            "        return operation() + len(Left.__name__)\n",
        )
        tm.that(planned, has="    # about Left\n    Left,  # stays\n")
        tm.that(planned, lacks="# goes")

    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize(
        "names",
        [
            "    Left,\n    compute as operation\n    ,\n",
            "    Left,\n    compute as operation,\n    other, third\n",
            "    compute as operation, other,\n    third,\n    Left,\n",
        ],
    )
    def test_retired_aliases_sharing_lines_keep_valid_syntax(
        self, tmp_path: Path, names: str
    ) -> None:
        """Whole-line removal applies only when every alias owns its line."""
        planned, _source_root, _root = self._retire_compute(
            tmp_path,
            f"from left.shared import (\n{names})\n\n\n"
            "class Reader:\n"
            "    @staticmethod\n"
            "    def run() -> int:\n"
            "        values = (operation, other, third)\n"
            "        return len(values) + len(Left.__name__)\n",
            helpers=(
                "\ndef other() -> int:\n    return 1\n"
                "\ndef third() -> int:\n    return 1\n"
            ),
        )
        tm.that(planned, lacks="compute as")
        tm.that(planned, has="Left")

    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize(
        "line",
        [
            "value = 1; from left.shared import compute",
            "from left.shared import compute; value = 1",
        ],
        ids=["statement-first", "import-first"],
    )
    def test_retired_import_beside_a_statement_on_its_line_keeps_the_statement(
        self, tmp_path: Path, line: str
    ) -> None:
        """A statement that shares the import's line stays valid when it leaves."""
        planned, source_root, root = self._retire_compute(
            tmp_path,
            "class Reader:\n"
            "    @staticmethod\n"
            "    def run() -> int:\n"
            f"        {line}\n"
            "        return value\n",
        )
        tm.that(planned, lacks="import compute")
        tm.ok(u.Cli.atomic_write_text_file(source_root / "reader.py", planned))
        tm.that(
            u.Tests.run_lazy_init_probe(
                "from reader import Reader\nprint(Reader.run())",
                python_paths=(str(source_root),),
                cwd=root,
            ),
            eq=["1"],
        )

    @FlextInfraTestRunner.nodes.mark.slow
    def test_rewired_import_stays_above_a_form_feed(self, tmp_path: Path) -> None:
        """An import rope rewrites stays in the import block above a page break."""
        planned, _source_root, _root = self._retire_compute(
            tmp_path,
            "import sys\n"
            "\x0c\n"
            "from left.shared import compute\n\n\n"
            "class Reader:\n"
            "    @staticmethod\n"
            "    def run() -> int:\n"
            "        return compute() + len(sys.argv)\n",
        )
        tm.that(planned, starts="import sys\n\x0c\n")
        tm.that(planned, has="from left.shared import Left\n")
        tm.that(planned, lacks="import compute")

    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize(
        "comment", ["# keep this note", "# noqa: F401"]
    )
    def test_rewired_import_keeps_its_line_comment(
        self, tmp_path: Path, comment: str
    ) -> None:
        """A trailing comment, ``# noqa`` included, survives the import rewrite."""
        planned, _source_root, _root = self._retire_compute(
            tmp_path,
            f"from left.shared import Left as Origin, compute as operation  {comment}\n"
            "\n\n"
            "class Reader:\n"
            "    @staticmethod\n"
            "    def run() -> int:\n"
            "        return operation() + len(Origin.__name__)\n",
        )
        tm.that(planned, lacks="compute as")
        tm.that(planned, has=comment)

    @FlextInfraTestRunner.nodes.mark.slow
    def test_retired_import_in_a_one_line_guard_never_leaves_it_empty(
        self, tmp_path: Path
    ) -> None:
        """``if c: import x`` keeps a valid ``if`` once the import leaves."""
        planned, _source_root, _root = self._retire_compute(
            tmp_path,
            "import sys\n\n\n"
            "class Reader:\n"
            "    @staticmethod\n"
            "    def run() -> int:\n"
            "        if sys.version_info >= (3, 13): from left.shared import compute\n"
            "        return 1\n",
        )
        tm.that(planned, lacks="import compute")
        tm.that(planned, has="        return 1\n")
