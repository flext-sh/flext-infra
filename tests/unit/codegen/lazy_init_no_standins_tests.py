"""The lazy-init generator emits only a name-to-module map and installs it last.

Copyright (c) 2026 FLEXT Team. All rights reserved.
SPDX-License-Identifier: MIT
"""

from __future__ import annotations

import ast
from typing import TYPE_CHECKING

import flext_infra
from tests import c, tm, u

if TYPE_CHECKING:
    from pathlib import Path

pytestmark = flext_infra.FlextInfraTestRunner.nodes.mark.slow


class TestsFlextInfraLazyInitNoStandins:
    """No stand-in, deferred member, eager binding or removed name is emitted."""

    REMOVED_TEXT = c.Infra.LAZY_REMOVED_NAMES
    BANNED_RENDER_TEXT = (
        *REMOVED_TEXT,
        "tuple(_LAZY_IMPORTS)",
        "if not TYPE_CHECKING",
    )

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_generated_initializer_is_a_pure_map_installed_last(
        tmp_path: Path,
    ) -> None:
        """A facade root publishes name to module and ends with the installer."""
        repository_root, package_root = u.Tests.LazyInit.demo_models_workspace(tmp_path)
        content = u.Tests.LazyInit.generated(repository_root, package_root)

        tm.that(content, has='"m": ".models"')
        literal = content.index("_LAZY_IMPORTS: dict[str, str | tuple[str, str]] = {")
        names = content.index("__all__ = (")
        installer = content.index("install_lazy_exports(__name__")
        tm.that(literal < names < installer, eq=True)
        for removed in TestsFlextInfraLazyInitNoStandins.BANNED_RENDER_TEXT:
            tm.fail(removed in content, msg=removed)
        tail = content.rstrip().splitlines()[-1]
        tm.that(tail, eq="install_lazy_exports(__name__, globals(), _LAZY_IMPORTS)")
        tm.that(content, lacks="public_exports")

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_generated_all_literal_equals_the_lazy_map_keys(tmp_path: Path) -> None:
        """``__all__`` is a literal tuple of the ``_LAZY_IMPORTS`` keys, same order."""
        repository_root, package_root = u.Tests.demo_lazy_init_workspace(tmp_path)
        for stem, class_name, alias in (
            ("models", "FlextModelsDemo", "m"),
            ("utilities", "FlextUtilitiesDemo", "u"),
        ):
            u.Tests.write_lazy_init_namespace_module(
                package_root / f"{stem}.py",
                class_name=class_name,
                alias=alias,
                docstring="Namespace.",
            )

        content = u.Tests.LazyInit.generated(repository_root, package_root)
        tree = ast.parse(content)
        mapping_keys: list[str] = []
        declared_all: list[str] = []
        for node in tree.body:
            if isinstance(node, ast.AnnAssign) and isinstance(node.value, ast.Dict):
                mapping_keys = [ast.literal_eval(key) for key in node.value.keys if key]
            if isinstance(node, ast.Assign) and isinstance(node.value, ast.Tuple):
                declared_all = [ast.literal_eval(item) for item in node.value.elts]
        tm.that(len(mapping_keys) > 0, eq=True)
        tm.that(declared_all, eq=mapping_keys)
        for banned in TestsFlextInfraLazyInitNoStandins.BANNED_RENDER_TEXT:
            tm.that(content, lacks=banned)

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_generator_refuses_a_removed_lazy_name() -> None:
        """Emitted text or a keyword naming a removed name raises, never ships."""
        refuse = u.Infra.lazy_init_refuse_removed
        for name in TestsFlextInfraLazyInitNoStandins.REMOVED_TEXT:
            with flext_infra.FlextInfraTestRunner.nodes.raises(ValueError, match=name):
                refuse(f'_LAZY_IMPORTS = {{"{name}": ".owner"}}\n')
            with flext_infra.FlextInfraTestRunner.nodes.raises(ValueError, match=name):
                refuse(f"install_lazy_exports(__name__, globals(), {{}}, {name}=1)\n")
        refuse('_LAZY_IMPORTS = {"Public": ".owner"}\n')

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_generator_refuses_the_public_exports_keyword() -> None:
        """The removed ``public_exports`` keyword is refused, never emitted."""
        tm.that(c.Infra.LAZY_REMOVED_NAMES, has="public_exports")
        with flext_infra.FlextInfraTestRunner.nodes.raises(
            ValueError, match="public_exports"
        ):
            u.Infra.lazy_init_refuse_removed(
                "install_lazy_exports(__name__, globals(), _LAZY_IMPORTS, "
                "public_exports=__all__)\n"
            )

    @staticmethod
    @flext_infra.FlextInfraTestRunner.nodes.mark.slow
    def test_module_export_renders_as_path_and_empty_attribute() -> None:
        """A module export is ``(path, "")``; a member export stays a plain string."""
        rendered = u.Infra.lazy_init_mapping({
            "sub": ("pkg.sub", ""),
            "Member": ("pkg.models", "Member"),
        })

        tm.that(rendered, has='"sub": ("pkg.sub", "")')
        tm.that(rendered, has='"Member": "pkg.models"')
        tm.that(rendered, lacks='"sub": "pkg.sub"')


__all__: list[str] = ["TestsFlextInfraLazyInitNoStandins"]
