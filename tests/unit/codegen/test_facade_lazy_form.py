"""A facade in the lazy form opens without its parts and inherits them.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import ast
from typing import TYPE_CHECKING

from rope.base.project import Project

from tests import infra, m, tm, u

if TYPE_CHECKING:
    from pathlib import Path

_COMPOSED = '''"""Sample facade — thin composition."""

from __future__ import annotations

from flext_cli import FlextCliUtilities

from flext_sample._utilities import (
    FlextSampleUtilitiesGit,
    FlextSampleUtilitiesText,
)


class FlextSampleUtilities(FlextCliUtilities, FlextSampleUtilitiesText):
    """Sample utilities.

    Second line of the documentation.
    """

    class Sample(FlextCliUtilities.Cli, FlextSampleUtilitiesGit):
        """Sample namespace."""


u = FlextSampleUtilities
__all__: list[str] = ["FlextSampleUtilities", "u"]
'''


class TestsFlextInfraFacadeLazyForm:
    """The two views of one facade state the same composition."""

    @staticmethod
    def test_running_view_lists_every_part_by_package_and_exported_name() -> None:
        """A parent facade and a dotted base are parts, in declared order."""
        lazy = tm.ok(u.Infra.facade_lazy_source(_COMPOSED))
        running, _, typed = lazy.partition("\nelse:\n")
        tm.that(
            running,
            has=[
                "if not TYPE_CHECKING:\n",
                "class FlextSampleUtilities(metaclass=FlextLazyNamespaceMeta):",
                "class Sample(metaclass=FlextLazyNamespaceMeta):",
                (
                    "lazy_namespace(FlextSampleUtilities.Sample, "
                    "(('flext_cli', 'FlextCliUtilities.Cli'), "
                    "('flext_sample._utilities', 'FlextSampleUtilitiesGit')))"
                ),
                (
                    "lazy_namespace(FlextSampleUtilities, "
                    "(('flext_cli', 'FlextCliUtilities'), "
                    "('flext_sample._utilities', 'FlextSampleUtilitiesText')))"
                ),
            ],
            lacks="from flext_sample._utilities import",
        )
        tm.that(
            typed,
            has=[
                "    from flext_cli import FlextCliUtilities\n",
                (
                    "    class FlextSampleUtilities("
                    "FlextCliUtilities, FlextSampleUtilitiesText):"
                ),
            ],
        )

    @staticmethod
    def test_both_views_state_the_same_parts_in_the_same_order() -> None:
        """What runs and what is type-checked never compose different classes."""
        views = ast.parse(tm.ok(u.Infra.facade_lazy_source(_COMPOSED)))
        guard = next(node for node in views.body if isinstance(node, ast.If))
        running = [
            [name for _package, name in ast.literal_eval(node.value.args[1])]
            for node in guard.body
            if isinstance(node, ast.Expr) and isinstance(node.value, ast.Call)
        ]
        owner = next(node for node in guard.orelse if isinstance(node, ast.ClassDef))
        nested = next(node for node in owner.body if isinstance(node, ast.ClassDef))
        typed = [[ast.unparse(base) for base in node.bases] for node in (nested, owner)]
        tm.that(running, eq=typed)
        tm.that(
            typed,
            eq=[
                ["FlextCliUtilities.Cli", "FlextSampleUtilitiesGit"],
                ["FlextCliUtilities", "FlextSampleUtilitiesText"],
            ],
        )

    @staticmethod
    def test_rope_reads_the_inheritance_of_the_lazy_form(tmp_path: Path) -> None:
        """The codemod resolves an inherited member through the lazy facade."""
        package = tmp_path / "sample"
        package.mkdir()
        (package / "__init__.py").write_text("", encoding="utf-8")
        (package / "parts.py").write_text(
            "class Part:\n    LIMIT: int = 1\n", encoding="utf-8"
        )
        composed = (
            "from sample.parts import Part\n\n\n"
            'class Facade(Part):\n    """Sample."""\n\n\nu = Facade\n'
        )
        (package / "facade.py").write_text(
            tm.ok(u.Infra.facade_lazy_source(composed)), encoding="utf-8"
        )
        project = Project(str(tmp_path), ropefolder=None)
        try:
            published = project.get_module("sample.facade").get_attributes()
            tm.that("LIMIT" in published["u"].get_object().get_attributes(), eq=True)
        finally:
            project.close()

    @staticmethod
    def test_class_order_reads_the_bases_of_the_composed_view(tmp_path: Path) -> None:
        """A heir of a lazy facade is ordered over the parts, never in a cycle."""
        root, package = u.Tests.create_lazy_init_workspace(tmp_path)
        name = package.name
        (package / "parts.py").write_text("class Part:\n    pass\n", encoding="utf-8")
        composed = f"from {name}.parts import Part\n\n\nclass Facade(Part):\n    pass\n"
        (package / "facade.py").write_text(
            tm.ok(u.Infra.facade_lazy_source(composed)), encoding="utf-8"
        )
        heir = package / "heir.py"
        heir.write_text(
            f"from {name}.facade import Facade\nfrom {name}.parts import Part\n\n\n"
            "class Heir(Facade):\n    pass\n",
            encoding="utf-8",
        )
        sources = {f"{name}.heir": (heir, heir.read_text(encoding="utf-8"))}
        references = tuple(
            m.Infra.SourceClassReference(
                target=f"{name}.heir",
                attributes=(member,),
                qualified_base=f"{name}.heir.{member}",
            )
            for member in ("Part", "Facade", "Heir")
        )
        with infra.rope_workspace(root) as workspace:
            order = u.Infra.source_class_order(
                workspace.rope_project, sources, references
            )
        tm.that(order, eq=tuple(item.qualified_base for item in reversed(references)))

    @staticmethod
    def test_facade_outside_the_importable_package_stays_composed(
        tmp_path: Path,
    ) -> None:
        """Internal tiers hold authored members, so their facades keep one view."""
        path = tmp_path / "tests" / "utilities.py"
        tm.that(
            tm.ok(u.Infra.facade_published_source(tmp_path, path, _COMPOSED)),
            eq=_COMPOSED,
        )

    @staticmethod
    def test_lazy_form_is_stable_and_returns_to_the_composed_source() -> None:
        """Writing the form again changes no byte, and nothing is lost."""
        lazy = tm.ok(u.Infra.facade_lazy_source(_COMPOSED))
        tm.that(tm.ok(u.Infra.facade_lazy_source(lazy)), eq=lazy)
        composed = u.Infra.facade_composed_source(lazy)
        tm.that(composed, lacks=["TYPE_CHECKING", "lazy_namespace"])
        tm.that(tm.ok(u.Infra.facade_lazy_source(composed)), eq=lazy)

    @staticmethod
    def test_facade_without_parts_keeps_its_source() -> None:
        """A class that inherits nothing has nothing to defer."""
        source = 'class FlextSample:\n    """Sample."""\n'
        tm.that(tm.ok(u.Infra.facade_lazy_source(source)), eq=source)

    @staticmethod
    def test_member_of_the_facade_itself_is_refused() -> None:
        """Authored code would exist twice, so the form is refused."""
        source = _COMPOSED.replace(
            '        """Sample namespace."""', "        LIMIT: int = 3"
        )
        tm.fail(u.Infra.facade_lazy_source(source), has="declares a member of its own")

    @staticmethod
    def test_base_the_module_does_not_import_is_refused() -> None:
        """A part without a package cannot be resolved on first use."""
        source = _COMPOSED.replace("from flext_cli import FlextCliUtilities\n", "")
        tm.fail(
            u.Infra.facade_lazy_source(source),
            has="which it does not import",
        )
