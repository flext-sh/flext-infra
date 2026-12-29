"""Import law: forward bindings that load a forbidden library (ADR-028 D10).

An annotation-only binding moves under ``TYPE_CHECKING`` only when its
module postpones annotations, nothing evaluates them, no other module reads
the name through it, and its target reaches a library the importing
surface's fresh-import contract forbids. Every other binding keeps its place.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from tests import FlextInfraTestRunner, c, tm, u
from tests.unit.refactor import TestsFlextInfraRefactorImportNormalizationSupport

pytestmark = FlextInfraTestRunner.nodes.mark.slow

if TYPE_CHECKING:
    from pathlib import Path


class TestsFlextInfraRefactorImportHeavyDeferral(
    TestsFlextInfraRefactorImportNormalizationSupport,
):
    """Observe placement through ``normalize_import_source`` on a real project."""

    FUTURE = "from __future__ import annotations\n\n"
    HEAVY = "from heavy_lib import Thing\n"

    @classmethod
    @FlextInfraTestRunner.nodes.mark.parametrize(
        "engine", ["jsonschema", "markdown_it"]
    )
    def test_operation_keeps_the_lazy_package_read(
        cls, tmp_path: Path, engine: str
    ) -> None:
        """Import normalization must not open a provider before the operation."""
        project, module = cls._workspace(tmp_path)
        (module.parent.parent / "api.py").write_text(
            f"import {engine}\n\nclass DemoApi:\n    pass\n\n__all__ = ['DemoApi']\n",
            encoding=c.DEFAULT_ENCODING,
        )
        source = "import demo_pkg\n\n\ndef build():\n    return demo_pkg.DemoApi()\n"
        placed = cls._placed(project, module, source)
        tm.that(placed, has="return demo_pkg.DemoApi()")
        tm.that(placed, lacks="from demo_pkg import DemoApi")
        promoted = (
            "from demo_pkg import DemoApi\n\n\ndef build():\n    return DemoApi()\n"
        )
        restored = cls._placed(project, module, promoted)
        tm.that(restored, has="return demo_pkg.DemoApi()")

    @classmethod
    def _workspace(cls, tmp_path: Path) -> tuple[Path, Path]:
        """Add a library that loads pydantic and one that loads nothing.

        Returns:
            The project root and the ``u`` family module path.

        """
        project, package = cls._project(tmp_path)
        source = package.parent
        for name, body in (
            ("heavy_lib", "import pydantic\n\nclass Thing:\n    pass\n"),
            ("light_lib", "class Thing:\n    pass\n"),
        ):
            (source / name).mkdir()
            (source / name / "__init__.py").write_text(
                body, encoding=c.DEFAULT_ENCODING
            )
        return project, package / "_utilities" / "worker.py"

    @staticmethod
    def _placed(project: Path, module: Path, source: str) -> str:
        """Normalize one module twice and require the second pass to keep it.

        Returns:
            The normalized source.

        """
        module.write_text(source, encoding=c.DEFAULT_ENCODING)
        first = tm.ok(
            u.Infra.normalize_import_source(
                project_root=project, file_path=module, source=source
            )
        )
        module.write_text(first, encoding=c.DEFAULT_ENCODING)
        second = tm.ok(
            u.Infra.normalize_import_source(
                project_root=project, file_path=module, source=first
            )
        )
        tm.that(second, eq=first)
        return first

    @staticmethod
    def _deferred(normalized: str, statement: str) -> bool:
        """Return whether ``statement`` sits in the module's TYPE_CHECKING block.

        Returns:
            Whether the import is deferred.

        """
        guard = normalized.find("if TYPE_CHECKING:")
        return guard != -1 and normalized.find(f"    {statement}", guard) != -1

    @classmethod
    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize(
        "body",
        [
            "def run(value: Thing) -> Thing:\n    return value\n",
            "def run[T: Thing](value: T) -> T:\n    return value\n",
            (
                "def run(value: Thing) -> None:\n    pass\n\n"
                "class Other:\n    def run(self) -> None:\n        pass\n\n"
                "registered = Other\n"
            ),
        ],
        ids=["signature", "type-parameter-bound", "unrelated-method"],
    )
    def test_annotation_only_heavy_binding_is_deferred(
        cls, tmp_path: Path, body: str
    ) -> None:
        """A signature-only read of a pydantic-loading target leaves runtime."""
        project, module = cls._workspace(tmp_path)
        normalized = cls._placed(project, module, f"{cls.FUTURE}{cls.HEAVY}\n\n{body}")
        tm.ok(cls._deferred(normalized, cls.HEAVY.strip()))
        tm.that(normalized.count("if TYPE_CHECKING:"), eq=1)

    @classmethod
    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize(
        "body",
        [
            "class Child(Thing):\n    pass\n",
            "class Box[T: Thing]:\n    pass\n",
            "@Thing\ndef run() -> None:\n    return None\n",
            "def run(value: object = Thing) -> object:\n    return value\n",
            "type Alias = Thing\n",
            (
                "from pydantic import BaseModel\n\n"
                "class Record(BaseModel):\n    value: Thing\n"
            ),
            (
                "from pydantic import validate_call\n\n"
                "@validate_call\ndef run(value: Thing) -> None:\n    return None\n"
            ),
            (
                "from typing import get_type_hints\n\n"
                "def run(value: Thing) -> object:\n    return get_type_hints(run)\n"
            ),
            "def run(value: object) -> bool:\n    return isinstance(value, Thing)\n",
            (
                "def run(value: Thing) -> None:\n    return None\n\n"
                "__all__ = ['Thing', 'run']\n"
            ),
        ],
        ids=[
            "class-base",
            "class-type-parameter",
            "decorator",
            "default-value",
            "type-alias",
            "pydantic-field",
            "validate-call",
            "get-type-hints",
            "isinstance",
            "reexported",
        ],
    )
    def test_runtime_or_published_binding_keeps_its_place(
        cls, tmp_path: Path, body: str
    ) -> None:
        """An executed, evaluated or published read keeps the runtime import."""
        project, module = cls._workspace(tmp_path)
        normalized = cls._placed(project, module, f"{cls.FUTURE}{cls.HEAVY}\n\n{body}")
        tm.fail(cls._deferred(normalized, cls.HEAVY.strip()))
        tm.that(normalized, has=cls.HEAVY)

    @classmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_name_read_through_the_module_keeps_its_place(cls, tmp_path: Path) -> None:
        """Another module importing the name from this one keeps it at runtime."""
        project, module = cls._workspace(tmp_path)
        (module.parent / "reader.py").write_text(
            "from demo_pkg._utilities.worker import Thing\n\nVALUE = Thing\n",
            encoding=c.DEFAULT_ENCODING,
        )
        normalized = cls._placed(
            project,
            module,
            f"{cls.FUTURE}{cls.HEAVY}\n\ndef run(value: Thing) -> None:\n"
            "    return None\n",
        )
        tm.fail(cls._deferred(normalized, cls.HEAVY.strip()))

    @classmethod
    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize(
        ("future", "library"),
        [("", "heavy_lib"), ("from __future__ import annotations\n\n", "light_lib")],
        ids=["evaluated-annotations", "allowed-target"],
    )
    def test_evaluated_or_allowed_binding_keeps_its_place(
        cls, tmp_path: Path, future: str, library: str
    ) -> None:
        """No postponed annotations, or no forbidden library, keeps the import."""
        project, module = cls._workspace(tmp_path)
        statement = f"from {library} import Thing"
        normalized = cls._placed(
            project,
            module,
            f"{future}{statement}\n\n\ndef run(value: Thing) -> None:\n"
            "    return None\n",
        )
        tm.fail(cls._deferred(normalized, statement))
        tm.that(normalized, has=f"{statement}\n")

    @classmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_deferred_binding_joins_the_existing_block(cls, tmp_path: Path) -> None:
        """A module with a TYPE_CHECKING block keeps exactly one."""
        project, module = cls._workspace(tmp_path)
        normalized = cls._placed(
            project,
            module,
            f"{cls.FUTURE}from typing import TYPE_CHECKING\n\n{cls.HEAVY}\n"
            "if TYPE_CHECKING:\n    from pathlib import Path\n\n\n"
            "def run(value: Thing, where: Path) -> Thing:\n    return value\n",
        )
        tm.ok(cls._deferred(normalized, cls.HEAVY.strip()))
        tm.that(normalized.count("if TYPE_CHECKING:"), eq=1)

    SIGNATURE = "def run(value: Thing) -> None:\n    return None\n"

    @classmethod
    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize(
        "tail",
        [
            "from pydantic import validate_call\n\nchecked = validate_call(run)\n",
            "from pydantic import TypeAdapter\n\nadapter = TypeAdapter(run)\n",
            "import inspect\n\nSIGNATURE = inspect.signature(run, eval_str=True)\n",
            "from demo_pkg._utilities.other import register\n\nregister(run)\n",
            (
                "class Handler:\n"
                "    def run(self, value: Thing) -> None:\n        return None\n\n"
                "    def bind(self) -> object:\n        return self.run\n"
            ),
            (
                "from demo_pkg._utilities.other import register\n\n"
                "@register\nclass Box:\n"
                "    def run(self, value: Thing) -> None:\n        return None\n"
            ),
            (
                "from pydantic import TypeAdapter\n\n"
                "class Record:\n    value: Thing\n\n"
                "ADAPTER = TypeAdapter(Record)\n"
            ),
            (
                "from pydantic import BaseModel\n\n"
                "class Record:\n    value: Thing\n\n"
                "class Row(Record, BaseModel):\n    pass\n"
            ),
        ],
        ids=[
            "validate-call",
            "type-adapter",
            "signature",
            "register",
            "method",
            "decorated-class",
            "field-class",
            "field-class-mixed-into-a-model",
        ],
    )
    def test_function_handed_on_as_a_value_keeps_its_place(
        cls, tmp_path: Path, tail: str
    ) -> None:
        """A function or class handed to a reader may evaluate its annotations."""
        project, module = cls._workspace(tmp_path)
        (module.parent / "other.py").write_text(
            "def register(handler: object) -> object:\n    return handler\n",
            encoding=c.DEFAULT_ENCODING,
        )
        normalized = cls._placed(
            project, module, f"{cls.FUTURE}{cls.HEAVY}\n\n{cls.SIGNATURE}\n\n{tail}"
        )
        tm.fail(cls._deferred(normalized, cls.HEAVY.strip()))

    @classmethod
    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize(
        "reader",
        [
            "from .worker import Thing\n\nVALUE = Thing\n",
            "from demo_pkg._utilities.worker import *\n",
            "from demo_pkg._utilities import worker\n\nVALUE = worker.Thing\n",
            "import demo_pkg._utilities.worker as w\n\nVALUE = w.Thing\n",
            (
                "from pydantic import TypeAdapter\n\n"
                "from demo_pkg._utilities.worker import run\n\n"
                "ADAPTER = TypeAdapter(run)\n"
            ),
        ],
        ids=["relative", "star", "module-name", "module-alias", "evaluated-elsewhere"],
    )
    def test_any_read_through_the_module_keeps_its_place(
        cls, tmp_path: Path, reader: str
    ) -> None:
        """Any import that can reach the name through this module keeps it."""
        project, module = cls._workspace(tmp_path)
        (module.parent / "reader.py").write_text(reader, encoding=c.DEFAULT_ENCODING)
        normalized = cls._placed(
            project, module, f"{cls.FUTURE}{cls.HEAVY}\n\n{cls.SIGNATURE}"
        )
        tm.fail(cls._deferred(normalized, cls.HEAVY.strip()))

    @classmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_reader_added_later_in_the_same_process_is_seen(
        cls, tmp_path: Path
    ) -> None:
        """A reader written after an earlier pass still keeps the import."""
        project, module = cls._workspace(tmp_path)
        other = module.parent / "other.py"
        cls._placed(project, other, f"{cls.FUTURE}VALUE = 1\n")
        (module.parent / "reader.py").write_text(
            "from demo_pkg._utilities.worker import Thing\n\nVALUE = Thing\n",
            encoding=c.DEFAULT_ENCODING,
        )
        normalized = cls._placed(
            project, module, f"{cls.FUTURE}{cls.HEAVY}\n\n{cls.SIGNATURE}"
        )
        tm.fail(cls._deferred(normalized, cls.HEAVY.strip()))

    @classmethod
    @FlextInfraTestRunner.nodes.mark.slow
    def test_function_only_called_elsewhere_is_deferred(cls, tmp_path: Path) -> None:
        """Another module importing the function only to call it moves nothing."""
        project, module = cls._workspace(tmp_path)
        (module.parent / "reader.py").write_text(
            "from demo_pkg._utilities.worker import run\n\nrun(None)\n",
            encoding=c.DEFAULT_ENCODING,
        )
        normalized = cls._placed(
            project, module, f"{cls.FUTURE}{cls.HEAVY}\n\n{cls.SIGNATURE}"
        )
        tm.ok(cls._deferred(normalized, cls.HEAVY.strip()))

    BOX = "class Box:\n    def run(self, value: Thing) -> None:\n        return None\n"
    FIELDS = (
        "class Record:\n    value: Thing\n\n\n"
        "class Outer:\n    class Inner:\n        value: Thing\n"
    )

    ADAPT = (
        "from pydantic import TypeAdapter\n\n"
        "from demo_pkg._utilities import {name}\n\n"
        "ADAPTER = TypeAdapter({read})\n"
    )

    @classmethod
    @FlextInfraTestRunner.nodes.mark.slow
    @FlextInfraTestRunner.nodes.mark.parametrize(
        ("reader", "outcome"),
        [
            (ADAPT.format(name="run", read="run"), "kept"),
            (ADAPT.format(name="Box", read="Box.run"), "kept"),
            (
                (
                    "from demo_pkg._utilities import Box\n\n\n"
                    "class Child(Box):\n    pass\n"
                ),
                "moved",
            ),
            ("from demo_pkg._utilities import run\n\nrun(1)\n", "moved"),
            (ADAPT.format(name="Record", read="Record"), "field-kept"),
            (
                (
                    "from pydantic import BaseModel\n\n"
                    "from demo_pkg._utilities import Record\n\n\n"
                    "class Row(Record, BaseModel):\n    pass\n"
                ),
                "field-kept",
            ),
            (
                (
                    "from pydantic import BaseModel\n\n"
                    "from demo_pkg._utilities import Outer\n\n\n"
                    "class Row(Outer.Inner, BaseModel):\n    pass\n"
                ),
                "field-kept",
            ),
            ("from demo_pkg._utilities import Record\n\nRecord()\n", "field-moved"),
        ],
        ids=[
            "function-value",
            "method-value",
            "subclass",
            "call",
            "field-value",
            "field-mixed-into-a-model",
            "nested-field-mixed-into-a-model",
            "field-class-only-built",
        ],
    )
    def test_reader_through_the_lazy_package_is_resolved(
        cls, tmp_path: Path, reader: str, outcome: str
    ) -> None:
        """A name read through the package's lazy ``__init__`` is the module's."""
        project, module = cls._workspace(tmp_path)
        cls._lazy_init(
            module.parent,
            {
                "DemoHelper": ".helper",
                **dict.fromkeys(("run", "Box", "Record", "Outer"), ".worker"),
            },
        )
        (module.parent.parent / "services" / "reader.py").write_text(
            reader, encoding=c.DEFAULT_ENCODING
        )
        body = (
            cls.FIELDS
            if outcome.startswith("field-")
            else f"{cls.SIGNATURE}\n\n{cls.BOX}"
        )
        normalized = cls._placed(project, module, f"{cls.FUTURE}{cls.HEAVY}\n\n{body}")
        tm.that(
            cls._deferred(normalized, cls.HEAVY.strip()), eq=outcome.endswith("moved")
        )
